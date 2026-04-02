"""백그라운드 작업 스레드"""

import time
import subprocess
import platform
from PyQt6.QtCore import QThread, pyqtSignal
from PyQt6.QtWidgets import QApplication  # 🔥 추가
from core.translator import OllamaTranslator

class TranslateWorker(QThread):
    """번역 작업을 백그라운드에서 수행"""
    translated = pyqtSignal(int, str)      # (row_index, translated_text)
    progress = pyqtSignal(int, int, float) # 🔹 (current, total, remaining_seconds)
    finished = pyqtSignal()
    stopped = pyqtSignal()
    error = pyqtSignal(str)
    
    def __init__(self, texts: list, translate_indices: list, translator: OllamaTranslator):
        super().__init__()
        self.texts = texts
        self.translate_indices = translate_indices
        self.translator = translator
        self._abort = False
        self._completed_times = []  # 🔹 번역 소요 시간 기록
    
    def stop(self):
        """외부에서 중단 요청"""
        self._abort = True
    
    def run(self):
        total = len(self.texts)
        
        for i, text in enumerate(self.texts):
            if self._abort:
                self.stopped.emit()
                return
            
            if not text or not text.strip():
                continue
            
            item_start = time.time()  # 🔹 시작 시간 기록
            try:
                translated = self.translator.translate(text)
                real_row = self.translate_indices[i]
                self.translated.emit(real_row, translated)
            except Exception as e:
                self.error.emit(f"Row {i}: {e}")
            
            # 🔹 소요 시간 기록 및 남은 시간 계산
            item_elapsed = time.time() - item_start
            self._completed_times.append(item_elapsed)
            
            completed = i + 1
            remaining = total - completed
            avg_time = sum(self._completed_times) / len(self._completed_times) if self._completed_times else 0
            remaining_seconds = remaining * avg_time  # 🔹 남은 시간 추정
            
            self.progress.emit(completed, total, remaining_seconds)
            QApplication.processEvents()
        
        if not self._abort:
            self.finished.emit()


class StopWorker(QThread):
    """정지 → 정리 → 재시작 전담 워커"""
    
    status = pyqtSignal(str)
    finished = pyqtSignal()
    
    def __init__(self, main_window_ref):
        super().__init__()
        self.main = main_window_ref
        self._abort = False
    
    def run(self):
        try:
            # 1. Ollama 서버 강제 종료
            self._safe_emit("💀 Ollama 서버 종료 중...")
            self._kill_ollama()
            if self._wait_or_abort(1.0): return  # 1초 대기
            self._safe_emit("✅ Ollama 서버 종료 확인")
            
            # 2. 모든 작업 스레드 강제 종료
            self._safe_emit("🧹 작업 스레드 정리 중...")
            self._kill_all_workers()
            if self._wait_or_abort(0.5): return  # 0.5초 대기
            self._safe_emit("✅ 작업 스레드 정리 완료")
            
            # 3. 잠시 대기
            if self._wait_or_abort(1.0): return  # 1초 대기
            
            # 4. Ollama 자동 재시작
            self._safe_emit("🔄 Ollama 서버 재시작 중...")
            self._start_ollama()
            if self._wait_or_abort(2.0): return  # 2초 대기
            self._safe_emit("✅ Ollama 서버 재시작 성공")
            
            self._safe_emit("🎉 모든 정지/재시작 작업 완료")
            
        except Exception as e:
            self._safe_emit(f"⚠️ 오류 발생: {e}")
        finally:
            try:
                self.finished.emit()
            except:
                pass
    
    def _safe_emit(self, msg: str):
        try:
            if not self._abort:
                self.status.emit(msg)
        except:
            pass
    
    def _wait_or_abort(self, seconds: float) -> bool:
        """지정된 시간 동안 대기하되, 중단 요청이 오면 즉시 종료"""
        start_time = time.time()
        while time.time() - start_time < seconds:
            if self._abort:
                return True
            time.sleep(0.1)
        return False
    
    def stop(self):
        """외부에서 중단 요청"""
        self._abort = True
    
    def _kill_ollama(self):
        """Ollama 프료"""
        try:
            system = platform.system()
            if system == "Windows":
                # Windows: taskkill 명령어 사용
                kwargs = {"creationflags": subprocess.CREATE_NO_WINDOW} if hasattr(subprocess, "CREATE_NO_WINDOW") else {}
                subprocess.run(["taskkill", "/F", "/IM", "ollama.exe"], capture_output=True, **kwargs)
            else:
                # Linux/Mac: pkill 명령어 사용
                subprocess.run(["pkill", "-f", "ollama"], capture_output=True)
        except Exception as e:
            print(f"Ollama 종료 오류: {e}")
    
    def _kill_all_workers(self):
        """모든 작업 스레드 종료"""
        # 번역 스레드 종료
        if self.main and hasattr(self.main, 'worker') and self.main.worker:
            if self.main.worker.isRunning():
                self.main.worker.stop()  # 외부에서 중단 요청
                self.main.worker.wait(2000)  # 2초 대기 후 강제 종료
        
        # 검증 스레드 종료
        if self.main and hasattr(self.main, 'verify_worker') and self.main.verify_worker:
            if self.main.verify_worker.isRunning():
                self.main.verify_worker.stop()  # 외부에서 중단 요청
                self.main.verify_worker.wait(2000)  # 2초 대기 후 강제 종료
    
    def _start_ollama(self):
        """Ollama 서버 재시작"""
        try:
            subprocess.Popen(
                ["ollama", "serve"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NO_WINDOW | subprocess.DETACHED_PROCESS if hasattr(subprocess, "CREATE_NO_WINDOW") else 0
            )
        except Exception as e:
            print(f"Ollama 재시작 오류: {e}")


# 🔥 VerifyWorker 추가
class VerifyWorker(QThread):
    # 신호 정의
    verified = pyqtSignal(int, str)  # row, new_translation
    progress = pyqtSignal(int, int, float)  # current, total, remaining_time
    finished = pyqtSignal()
    stopped = pyqtSignal()
    error = pyqtSignal(str)

    def __init__(self, rows, texts, indices, translator):
        super().__init__()
        self.rows = rows
        self.texts = texts
        self.indices = indices
        self.translator = translator
        self._stop_flag = False

    def stop(self):
        self._stop_flag = True

    def run(self):
        start_time = time.time()
        total = len(self.texts)

        for i, text in enumerate(self.texts):
            if self._stop_flag:
                self.stopped.emit()
                return

            try:
                response = self.translator.translate(text)
                if not response:
                    continue

                # 🔥 "번역:"이 있으면 그 이후 내용을 번역문으로 간주
                # 없으면 응답 전체를 번역문으로 간주
                full_response = response.strip()
                if "번역:" in full_response:
                    new_translation = full_response.split("번역:")[1].strip()
                else:
                    # "번역:" 없으면, 응답 전체를 번역문으로 간주 (필요 시 정규식 등으로 정제)
                    new_translation = full_response

                # 번역문이 있으면 업데이트
                if new_translation.strip():
                    row = self.rows[i]
                    self.verified.emit(row, new_translation)
                    # GUI 업데이트 즉시 반영
                    QApplication.processEvents()

                # 진행 상태 계산
                elapsed = time.time() - start_time
                avg_time_per_item = elapsed / (i + 1)
                remaining_time = avg_time_per_item * (total - (i + 1))

                self.progress.emit(i + 1, total, remaining_time)
                # 진행 상태도 즉시 업데이트
                QApplication.processEvents()

            except Exception as e:
                self.error.emit(str(e))

        self.finished.emit()