# -*- coding: utf-8 -*-
"""메인 윈도우 클래스"""

import os
import json
import csv
import re
from PyQt6.QtWidgets import (
    QFileDialog, QTableWidgetItem, 
    QMessageBox, QHeaderView
)
from core.config import ConfigManager
from core.translator import OllamaTranslator
from core.workers import TranslateWorker, StopWorker, VerifyWorker
from widgets.checkbox import CheckBoxWidget
from utils.constants import DEFAULT_SYSTEM_PROMPT, ColumnIndex, CSV_HEADERS


class JsonTransTool:
    """메인 윈도우 클래스"""
    
    def __init__(self, ui_class, form_class):
        # 🔧 다중 상속: Ui_Class 먼저, Form_Class 나중
        class MainWindow(ui_class, form_class):
            pass
        
        self.window = MainWindow()
        self.window.setupUi(self.window)
        
        # 🔧 모든 메서드를 window 인스턴스에 바인딩
        self._bind_methods()
        
        # 설정 관리자 초기화
        self.config = ConfigManager()
        
        # 변수 초기화
        self.target_dir = ""
        self.current_data = []
        self.translator = None
        self.all_checked = True
        self.is_translating = False
        self.worker = None
        self.stop_worker = None
        
        # 🔥 검증 관련 변수 추가
        self.is_verifying = False
        self.verify_worker = None
        
        # 테이블 설정
        self.setup_table()
        
        # 버튼 연결
        self._connect_signals()
        
        # 헤더 클릭 시 전체 선택/해제
        self.window.result_tableWidget.horizontalHeader().sectionClicked.connect(self.on_header_clicked)
        
        # 설정 로드
        self.load_settings()
        
        # 초기 모델 목록 로드
        self.refresh_models()
        
        self.log_message(f"프로그램 준비 완료. (INI: {self.config.get_ini_path()})")
    
    def _bind_methods(self):
        """메서드를 window 인스턴스에 바인딩"""
        self.window.setup_table = self.setup_table
        self.window.on_header_clicked = self.on_header_clicked
        self.window.log_message = self.log_message
        self.window.load_settings = self.load_settings
        self.window.save_settings = self.save_settings
        self.window.closeEvent = self.closeEvent
        self.window.select_folder = self.select_folder
        self.window.refresh_models = self.refresh_models
        self.window.find_strings = self.find_strings
        self.window.extract_text = self.extract_text
        self.window.load_csv = self.load_csv
        self.window.get_selected_rows = self.get_selected_rows
        self.window.translate_text = self.translate_text
        self.window.stop_translation = self.stop_translation
        self.window.verify_translations = self.verify_translations  # 🔥 추가
        self.window.on_stop_status = self.on_stop_status
        self.window.on_stop_finished = self.on_stop_finished
        self.window.on_translated = self.on_translated
        self.window.on_translate_progress = self.on_translate_progress
        self.window.on_translate_finished = self.on_translate_finished
        self.window.on_translate_stopped = self.on_translate_stopped
        self.window.on_translate_error = self.on_translate_error
        self.window.on_verified = self.on_verified  # 🔥 추가
        self.window.on_verify_progress = self.on_verify_progress  # 🔥 추가
        self.window.on_verify_finished = self.on_verify_finished  # 🔥 추가
        self.window.on_verify_stopped = self.on_verify_stopped  # 🔥 추가
        self.window.on_verify_error = self.on_verify_error  # 🔥 추가
        self.window._reset_translation_state = self._reset_translation_state
        self.window._reset_verification_state = self._reset_verification_state  # 🔥 추가
        self.window.rebuild_json = self.rebuild_json
        self.window._connect_signals = self._connect_signals
        self.window._set_ui_enabled = self._set_ui_enabled
        self.window._set_ui_enabled_for_verification = self._set_ui_enabled_for_verification  # 🔥 추가
        self.window.populate_table = self.populate_table
        self.window.stop_verification_or_translation = self.stop_verification_or_translation  # 🔥 추가
    
    def show(self):
        """윈도우 표시"""
        self.window.show()
    
    def setup_table(self):
        headers = ["선택", "File", "KeyPath", "Original", "Translated"]
        self.window.result_tableWidget.setColumnCount(5)
        self.window.result_tableWidget.setHorizontalHeaderLabels(headers)
        
        header = self.window.result_tableWidget.horizontalHeader()
        header.setSectionResizeMode(ColumnIndex.CHECK, QHeaderView.ResizeMode.ResizeToContents)
        
        # 🔥 0, 1, 2 열을 고정 크기로 설정
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        
        # 🔥 고정 크기 설정 (픽셀 단위)
        self.window.result_tableWidget.setColumnWidth(0, 30)
        self.window.result_tableWidget.setColumnWidth(1, 150)
        self.window.result_tableWidget.setColumnWidth(2, 150)
        
        # 🔥 3, 4 열 (Original, Translated)는 반반씩 차지
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)  # Original
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)  # Translated

    def on_header_clicked(self, logical_index: int):
        if logical_index == ColumnIndex.CHECK:
            self.all_checked = not self.all_checked
            row_count = self.window.result_tableWidget.rowCount()
            for row in range(row_count):
                widget = self.window.result_tableWidget.cellWidget(row, ColumnIndex.CHECK)
                if widget and isinstance(widget, CheckBoxWidget):
                    widget.checkbox.setChecked(self.all_checked)
            self.log_message(f"전체 {'선택' if self.all_checked else '해제'}")

    def log_message(self, message: str):
        print(f"[LOG] {message}")

    def load_settings(self):
        model = self.config.get('Settings', 'model', fallback='llama3')
        model_index = self.window.modelList_comboBox.findText(model)
        if model_index >= 0:
            self.window.modelList_comboBox.setCurrentIndex(model_index)
        
        folder_path = self.config.get('Settings', 'folder_path', fallback='')
        if folder_path and os.path.exists(folder_path):
            self.window.folderPath_lineEdit.setText(folder_path)
            self.target_dir = folder_path
        
        system_prompt = self.config.get('Settings', 'system_prompt', fallback='')
        if system_prompt:
            self.window.systemPrompt_plainTextEdit.setPlainText(system_prompt)
        else:
            self.window.systemPrompt_plainTextEdit.setPlainText(DEFAULT_SYSTEM_PROMPT)
        
        self.log_message("설정 로드 완료")

    def save_settings(self):
        self.config.set('Settings', 'model', self.window.modelList_comboBox.currentText())
        self.config.set('Settings', 'folder_path', self.window.folderPath_lineEdit.text())
        self.config.set('Settings', 'system_prompt', self.window.systemPrompt_plainTextEdit.toPlainText())
        self.config.save()
        self.log_message(f"설정 저장 완료: {self.config.get_ini_path()}")

    def closeEvent(self, event):
        if self.is_translating or self.is_verifying:
            reply = QMessageBox.question(
                self.window, "확인",
                "번역 또는 검증 중입니다. 정말 종료하시겠습니까?\n진행 중인 작업은 저장되지 않습니다.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            if reply != QMessageBox.StandardButton.Yes:
                event.ignore()
                return
        
        self.save_settings()
        event.accept()

    def select_folder(self):
        current_path = self.window.folderPath_lineEdit.text()

        if not current_path or not os.path.isdir(current_path):
            initial_path = ""
        else:
            initial_path = current_path

        folder = QFileDialog.getExistingDirectory(self.window, "폴더 선택", initial_path)

        if folder:
            self.target_dir = folder
            self.window.folderPath_lineEdit.setText(folder)
            self.log_message(f"작업 폴더 변경: {folder}")

    def refresh_models(self):
        current_model = self.window.modelList_comboBox.currentText()
        self.window.modelList_comboBox.clear()
        host = "http://localhost:11434"
        
        try:
            models = OllamaTranslator.get_available_models(host)
            if models:
                self.window.modelList_comboBox.addItems(models)
                self.log_message(f"모델 {len(models)}개 로드됨")
                model_index = self.window.modelList_comboBox.findText(current_model)
                if model_index >= 0:
                    self.window.modelList_comboBox.setCurrentIndex(model_index)
            else:
                self.window.modelList_comboBox.addItems(["llama3", "llama2", "gemma"])
                self.log_message("모델 목록을 불러올 수 없습니다. 기본 모델 추가됨")
        except Exception as e:
            self.window.modelList_comboBox.addItem("llama3")
            self.log_message(f"모델 로드 오류: {e}")

    def find_strings(self, obj, path: str = "", data_list: list = None, filename: str = ""):
        if data_list is None:
            data_list = []

        if isinstance(obj, dict):
            for k, v in obj.items():
                new_path = f"{path}.{k}" if path else k
                self.find_strings(v, new_path, data_list, filename)

        elif isinstance(obj, list):
            for i, v in enumerate(obj):
                new_path = f"{path}[{i}]"
                self.find_strings(v, new_path, data_list, filename)

        elif isinstance(obj, str) and obj.strip():
            is_dialogue_path_old = re.search(r'\.value(\.(\d+))?$|\.value\[\d+\]$', path)
            is_jrl_text_path = re.search(r'\.Text\.value\.\d+$', path)
            is_any_value_number = re.search(r'\.value\.(\d+)$|\.value\[(\d+)\]$', path)
            is_specific_key_value = re.search(r'\.(Tag|LocName|LocalizedName|Description|FirstName|LastName|Name|Comment)\.(value(\.\d+)?$|value\[\d+\]$)', path)

            if is_dialogue_path_old or is_jrl_text_path or is_any_value_number or is_specific_key_value:
                text_val = obj.strip()
                clean_text = re.sub(r'<[^>]+>', '', text_val).strip()
                if not clean_text or ("_" in text_val):
                    return

                data_list.append({
                    'File': filename,
                    'KeyPath': path,
                    'Original': text_val,
                    'Translated': ''
                })

        return data_list

    def extract_text(self):
        if self.is_translating:
            QMessageBox.warning(self.window, "주의", "번역 중입니다. 완료 후 실행해주세요.")
            return

        if not self.target_dir:
            QMessageBox.warning(self.window, "주의", "먼저 폴더를 선택해주세요.")
            return

        self.log_message(f"\n--- [{os.path.basename(self.target_dir)}] 추출 시작 ---")
        all_data = []

        # 🔥 JSON 파일 추출
        json_files = [f for f in os.listdir(self.target_dir) if f.endswith('.json')]
        for fname in json_files:
            self.log_message(f"JSON 분석 중: {fname}")
            file_path = os.path.join(self.target_dir, fname)

            content = None
            # UTF-8로 먼저 시도
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = json.load(f)
            except UnicodeDecodeError:
                self.log_message(f"UTF-8 실패, CP949로 재시도: {fname}")
                try:
                    # UTF-8 실패 시 CP949 (한국어 윈도우 기본 인코딩)로 시도
                    with open(file_path, 'r', encoding='cp949') as f:
                        content = json.load(f)
                except Exception as e:
                    self.log_message(f"CP949도 실패, 다른 인코딩 시도 또는 오류 ({fname}): {e}")
                    # 필요 시 다른 인코딩 (예: euc_kr) 추가 시도 가능
                    try:
                        with open(file_path, 'r', encoding='euc_kr') as f:
                            content = json.load(f)
                    except Exception as e2:
                        self.log_message(f"EUC-KR도 실패 ({fname}): {e2}")
                        continue # 모든 인코딩 시도 실패, 다음 파일로
            except Exception as e:
                self.log_message(f"기타 에러 ({fname}): {e}")
                continue # 기타 오류 발생 시 다음 파일로

            if content is not None:
                self.find_strings(content, "", all_data, fname)
            else:
                # 모든 인코딩 시도 후에도 content가 None이면 실패
                self.log_message(f"모든 인코딩 시도 실패로 인해 건너뜀: {fname}")
        
        self.populate_table(all_data)
        QMessageBox.information(self.window, "완료", f"{len(all_data)}개 문장 추출 완료!")

    def populate_table(self, data_list):
        headers = ["선택", "File", "KeyPath", "Original", "Translated"]
        self.window.result_tableWidget.setColumnCount(5)
        self.window.result_tableWidget.setHorizontalHeaderLabels(headers)

        self.window.result_tableWidget.setRowCount(len(data_list))
        self.all_checked = True

        for row, data in enumerate(data_list):
            check_widget = CheckBoxWidget(self.window, checked=True)
            self.window.result_tableWidget.setCellWidget(row, ColumnIndex.CHECK, check_widget)

            # 각 아이템 생성 및 설정
            file_item = QTableWidgetItem(data['File'])
            keypath_item = QTableWidgetItem(data['KeyPath'])
            original_item = QTableWidgetItem(data['Original'])
            translated_item = QTableWidgetItem(data['Translated'])

            self.window.result_tableWidget.setItem(row, ColumnIndex.FILE, file_item)
            self.window.result_tableWidget.setItem(row, ColumnIndex.KEYPATH, keypath_item)
            self.window.result_tableWidget.setItem(row, ColumnIndex.ORIGINAL, original_item)
            self.window.result_tableWidget.setItem(row, ColumnIndex.TRANSLATED, translated_item)

    def load_csv(self):
        """CSV 파일 불러오기"""
        if self.is_translating:
            QMessageBox.warning(self.window, "주의", "번역 중입니다. 완료 후 실행해주세요.")
            return

        # 🔥 folderPath_lineEdit에 있는 폴더를 기본 디렉토리로 설정
        default_dir = self.window.folderPath_lineEdit.text()
        if not default_dir or not os.path.isdir(default_dir):
            default_dir = ""  # 없으면 빈 문자열 (기본 홈 디렉토리 사용)

        # CSV 파일 선택 다이얼로그 (기본 디렉토리 지정)
        csv_path, _ = QFileDialog.getOpenFileName(
            self.window, 
            "CSV 파일 선택", 
            default_dir,  # 🔥 기본 디렉토리 지정
            "CSV Files (*.csv);;All Files (*)"
        )

        if not csv_path:
            return  # 사용자가 취소함

        try:
            with open(csv_path, 'r', encoding='utf-8-sig', newline='') as f:
                reader = csv.DictReader(f)  # 🔥 DictReader로 변경하면 키 기반 접근 가능
                data_list = [
                    {
                        'File': row['File'],
                        'KeyPath': row['KeyPath'],
                        'Original': row['Original'],
                        'Translated': row['Translated'] if 'Translated' in row else ''
                    }
                    for row in reader
                ]
        except KeyError:
            # CSV 헤더가 없는 경우, 일반 reader로 처리
            try:
                with open(csv_path, 'r', encoding='utf-8-sig', newline='') as f:
                    reader = csv.reader(f)
                    rows = list(reader)
                if not rows:
                    QMessageBox.information(self.window, "정보", "CSV 파일이 비어 있습니다.")
                    return
                # 헤더 없이 처리 (File, KeyPath, Original, Translated 순서로 가정)
                data_list = []
                for row in rows[1:]:  # 첫 번째 행은 헤더로 간주
                    data_list.append({
                        'File': row[0] if len(row) > 0 else "",
                        'KeyPath': row[1] if len(row) > 1 else "",
                        'Original': row[2] if len(row) > 2 else "",
                        'Translated': row[3] if len(row) > 3 else ""
                    })
            except Exception as e:
                QMessageBox.critical(self.window, "오류", f"CSV 파일 처리 실패: {e}")
                return
        except Exception as e:
            QMessageBox.critical(self.window, "오류", f"CSV 파일 읽기 실패: {e}")
            return

        # 🔥 테이블 채우는 로직도 별도 함수로 분리
        self.populate_table(data_list)

        self.log_message(f"CSV 파일에서 {len(data_list)}개 행 불러옴: {os.path.basename(csv_path)}")
        QMessageBox.information(self.window, "완료", f"{len(data_list)}개 행을 불러왔습니다.")

    def get_selected_rows(self) -> list:
        selected_rows = []
        row_count = self.window.result_tableWidget.rowCount()
        
        for row in range(row_count):
            widget = self.window.result_tableWidget.cellWidget(row, ColumnIndex.CHECK)
            if widget and isinstance(widget, CheckBoxWidget):
                if widget.checkbox.isChecked():
                    selected_rows.append(row)
        
        return selected_rows

    def translate_text(self):
        if self.is_translating:
            QMessageBox.warning(self.window, "주의", "이미 번역 중입니다.")
            return
        
        selected_rows = self.get_selected_rows()
        if not selected_rows:
            QMessageBox.warning(self.window, "주의", "선택된 행이 없습니다.")
            return
        
        model = self.window.modelList_comboBox.currentText()
        if not model:
            QMessageBox.warning(self.window, "주의", "모델을 선택해주세요.")
            return
        
        self.save_settings()
        
        system_prompt = self.window.systemPrompt_plainTextEdit.toPlainText()
        self.translator = OllamaTranslator(
            model=model,
            host="http://localhost:11434",
            system_prompt=system_prompt
        )
        
        texts_to_translate = []
        translate_indices = []
        
        for row in selected_rows:
            original = self.window.result_tableWidget.item(row, ColumnIndex.ORIGINAL)
            translated = self.window.result_tableWidget.item(row, ColumnIndex.TRANSLATED)
            
            if original and original.text().strip():
                if not translated or not translated.text().strip():
                    texts_to_translate.append(original.text())
                    translate_indices.append(row)
        
        if not texts_to_translate:
            QMessageBox.information(self.window, "알림", "번역할 텍스트가 없거나 이미 번역되었습니다.")
            return
        
        reply = QMessageBox.question(
            self.window, "번역 확인",
            f"선택된 {len(selected_rows)}개 행 중\n{len(texts_to_translate)}개 문장을 번역합니다.\n모델: {model}\n계속하시겠습니까?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        
        if reply != QMessageBox.StandardButton.Yes:
            return
        
        self.is_translating = True
        self._set_ui_enabled(False)
        
        self.worker = TranslateWorker(texts_to_translate, translate_indices, self.translator)
        self.worker.translated.connect(self.on_translated)
        self.worker.progress.connect(self.on_translate_progress)
        self.worker.finished.connect(self.on_translate_finished)
        self.worker.stopped.connect(self.on_translate_stopped)
        self.worker.error.connect(self.on_translate_error)
        self.worker.start()

    def stop_translation(self):
        if self.worker and self.is_translating:
            reply = QMessageBox.question(
                self.window, "중지 확인",
                "번역을 중지하고 Ollama 를 재시작하시겠습니까?\n지금까지 번역된 내용은 유지됩니다.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            if reply == QMessageBox.StandardButton.Yes:
                self.worker.stop()
                self.stop_worker = StopWorker(self)
                self.stop_worker.status.connect(self.on_stop_status)
                self.stop_worker.finished.connect(self.on_stop_finished)
                self.stop_worker.start()
                self.log_message("번역 중지 및 Ollama 재시작 요청됨...")

    # 🔥 검증 기능
    def verify_translations(self):
        """AI가 원문과 번역을 비교하여 적절한지 판단하고, 필요 시 다시 번역"""
        selected_rows = self.get_selected_rows()
        if not selected_rows:
            QMessageBox.warning(self.window, "주의", "선택된 행이 없습니다.")
            return

        self.log_message(f"선택된 행: {len(selected_rows)}개")

        model = self.window.modelList_comboBox.currentText()
        if not model:
            QMessageBox.warning(self.window, "주의", "모델을 선택해주세요.")
            return

        system_prompt = self.window.systemPrompt_plainTextEdit.toPlainText()

        # OllamaTranslator 초기화
        translator = OllamaTranslator(
            model=model,
            host="http://localhost:11434",
            system_prompt=system_prompt
        )

        # 비교용 프롬프트 생성
        texts_to_verify = []
        rows_to_update = []

        for row in selected_rows:
            original_item = self.window.result_tableWidget.item(row, ColumnIndex.ORIGINAL)
            translated_item = self.window.result_tableWidget.item(row, ColumnIndex.TRANSLATED)

            if not original_item or not translated_item:
                continue

            original_text = original_item.text()
            current_translation = translated_item.text()

            comparison_prompt = f"""
원문: {original_text}
번역: {current_translation}

이 번역이 원문을 얼마나 잘 전달하고 있는지 판단해주세요.
- 의미 전달이 부정확하거나, 어색한 표현이 있다면 "다시 번역"으로 판단해주세요.
- 의미가 정확히 전달되고 자연스럽다면 "적절함"으로 판단해주세요.

적절한지 판단하고, 필요하다면 다시 번역해주세요.
답변 형식은 아래와 같습니다:
- 판단: [적절함 / 다시 번역]
- 번역: [번역문]
            """

            texts_to_verify.append(comparison_prompt)
            rows_to_update.append(row)

        if not texts_to_verify:
            QMessageBox.information(self.window, "알림", "검증할 텍스트가 없습니다.")
            return

        reply = QMessageBox.question(
            self.window, "검증 확인",
            f"선택된 {len(selected_rows)}개 행 중\n{len(texts_to_verify)}개 문장을 검증합니다.\n계속하시겠습니까?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )

        if reply != QMessageBox.StandardButton.Yes:
            return

        self.is_verifying = True
        self._set_ui_enabled_for_verification(False)

        # VerifyWorker 초기화
        self.verify_worker = VerifyWorker(rows_to_update, texts_to_verify, rows_to_update, translator)
        self.verify_worker.verified.connect(self.on_verified)
        self.verify_worker.progress.connect(self.on_verify_progress)
        self.verify_worker.finished.connect(self.on_verify_finished)
        self.verify_worker.stopped.connect(self.on_verify_stopped)
        self.verify_worker.error.connect(self.on_verify_error)
        self.verify_worker.start()

    def stop_verification_or_translation(self):
        """번역 또는 검증 중지"""
        if self.verify_worker and self.is_verifying:
            reply = QMessageBox.question(
                self.window, "중지 확인",
                "검증을 중지하시겠습니까?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            if reply == QMessageBox.StandardButton.Yes:
                self.verify_worker.stop()
                self.log_message("검증 중지 요청됨...")
        elif self.worker and self.is_translating:
            reply = QMessageBox.question(
                self.window, "중지 확인",
                "번역을 중지하시겠습니까?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            if reply == QMessageBox.StandardButton.Yes:
                self.worker.stop()
                self.log_message("번역 중지 요청됨...")

    def _connect_signals(self):
        self.window.folderFind_pushButton.clicked.connect(self.select_folder)
        self.window.extract_pushButton.clicked.connect(self.extract_text)
        self.window.translate_pushButton.clicked.connect(self.translate_text)
        self.window.insert_pushButton.clicked.connect(self.rebuild_json)
        self.window.modelRefresh_pushButton.clicked.connect(self.refresh_models)
        self.window.csvLoad_pushButton.clicked.connect(self.load_csv)
        self.window.delLine_pushButton.clicked.connect(self.delete_mismatched_lines)
        self.window.verification_pushButton.clicked.connect(self.verify_translations)
        self.window.allStop_pushButton.clicked.connect(self.stop_verification_or_translation)
        self.window.allStop_pushButton.setEnabled(False)
        self.window.saveCSV_pushButton.clicked.connect(self.save_current_table_to_csv)            

    def save_current_table_to_csv(self):
        """현재 테이블의 모든 내용을 CSV 파일로 저장합니다."""
        if not self.target_dir:
            QMessageBox.warning(self.window, "주의", "먼저 폴더를 선택해주세요.")
            return

        # 저장할 CSV 파일 경로 선택
        # 기본 이름을 trans.csv로 설정
        initial_path = os.path.join(self.target_dir, "trans.csv")
        csv_path, _ = QFileDialog.getSaveFileName(
            self.window,
            "CSV 저장",
            initial_path,
            "CSV Files (*.csv);;All Files (*)"
        )

        if not csv_path:
            return # 사용자가 취소함

        try:
            with open(csv_path, 'w', encoding='utf-8-sig', newline='') as f:
                writer = csv.writer(f)
                # CSV 헤더 작성
                writer.writerow(CSV_HEADERS) # utils.constants 에 정의된 헤더 사용

                # 테이블의 모든 행을 순회
                row_count = self.window.result_tableWidget.rowCount() # <- row_count 정의
                for row in range(row_count):
                    # 각 열의 내용을 가져와서 CSV 행으로 작성
                    row_data = []
                    for col_idx in range(self.window.result_tableWidget.columnCount()):
                        item = self.window.result_tableWidget.item(row, col_idx)
                        # 셀 위젯(CheckBox)은 제외하고 텍스트만 저장
                        if item is not None:
                            row_data.append(item.text())
                        else:
                            # item이 None인 경우 (예: 셀 위젯만 있는 경우) 빈 문자열 추가
                            row_data.append("")
                    writer.writerow(row_data)

            self.log_message(f"CSV 저장 완료: {csv_path}")
            QMessageBox.information(self.window, "완료", f"테이블 내용이 {os.path.basename(csv_path)} 파일로 저장되었습니다.")

        except Exception as e:
            self.log_message(f"CSV 저장 실패: {e}")
            QMessageBox.critical(self.window, "오류", f"CSV 파일 저장 실패: {e}")

    def _set_ui_enabled(self, enabled: bool):
        self.window.translate_pushButton.setEnabled(enabled)
        self.window.extract_pushButton.setEnabled(enabled)
        self.window.insert_pushButton.setEnabled(enabled)
        if hasattr(self.window, 'csvLoad_pushButton'):
            self.window.csvLoad_pushButton.setEnabled(enabled)
        if hasattr(self.window, 'delLine_pushButton'):
            self.window.delLine_pushButton.setEnabled(enabled)
        if hasattr(self.window, 'verification_pushButton'):
            self.window.verification_pushButton.setEnabled(enabled)
        if hasattr(self.window, 'allStop_pushButton'):
            self.window.allStop_pushButton.setEnabled(not enabled)
        self.window.modelList_comboBox.setEnabled(enabled)
        self.window.systemPrompt_plainTextEdit.setEnabled(enabled)

    # 🔥 검증용 UI 활성화/비활성화
    def _set_ui_enabled_for_verification(self, enabled: bool):
        """검증 중 UI 활성화/비활성화"""
        self.window.translate_pushButton.setEnabled(enabled)
        self.window.extract_pushButton.setEnabled(enabled)
        self.window.insert_pushButton.setEnabled(enabled)
        self.window.csvLoad_pushButton.setEnabled(enabled)
        self.window.delLine_pushButton.setEnabled(enabled)
        self.window.verification_pushButton.setEnabled(enabled)
        if hasattr(self.window, 'allStop_pushButton'):
            self.window.allStop_pushButton.setEnabled(not enabled)
        self.window.modelList_comboBox.setEnabled(enabled)
        self.window.systemPrompt_plainTextEdit.setEnabled(enabled)

    def on_stop_status(self, msg: str):
        self.log_message(msg)
        self.window.setWindowTitle(msg)

    def on_stop_finished(self):
        self._reset_translation_state()
        self.window.setWindowTitle("JSON 번역 도구")
        QMessageBox.information(self.window, "완료", "Ollama 재시작이 완료되었습니다!")

    def on_translated(self, row: int, translated_text: str):
        self.window.result_tableWidget.setItem(row, ColumnIndex.TRANSLATED, QTableWidgetItem(translated_text))
        self.window.result_tableWidget.scrollToItem(self.window.result_tableWidget.item(row, ColumnIndex.TRANSLATED))

    def on_translate_progress(self, current: int, total: int, remaining_seconds: float):
        """번역 진행 상황 (남은 시간 포함)"""
        
        # 🔹 남은 시간 포맷팅
        if remaining_seconds < 60:
            time_str = f"{int(remaining_seconds)}초"
        elif remaining_seconds < 3600:
            minutes = int(remaining_seconds // 60)
            seconds = int(remaining_seconds % 60)
            time_str = f"{minutes}분 {seconds}초"
        else:
            hours = int(remaining_seconds // 3600)
            minutes = int((remaining_seconds % 3600) // 60)
            time_str = f"{hours}시간 {minutes}분"
        
        # 🔹 콘솔 로그
        progress_pct = (current / total) * 100
        self.log_message(f"번역 중: {current}/{total} ({progress_pct:.1f}%) - {time_str}")
        
        # 🔹 윈도우 제목 업데이트
        self.window.setWindowTitle(f"번역 중... {current}/{total} ({progress_pct:.1f}%) - {time_str}")

    def on_translate_finished(self):
        """번역 완료"""
        self._reset_translation_state()
        self.window.setWindowTitle("NWN1 번역 도구")  # 🔹 원래 제목으로 복구
        QMessageBox.information(self.window, "완료", "번역이 완료되었습니다!")
        self.log_message("번역 완료!")

    def on_translate_stopped(self):
        """번역 중지됨"""
        self._reset_translation_state()
        self.window.setWindowTitle("NWN1 번역 도구")  # 🔹 원래 제목으로 복구
        QMessageBox.information(self.window, "중지", "번역이 중지되었습니다.\n지금까지 번역된 내용은 저장됩니다.")
        self.log_message("번역 중지됨")

    def on_translate_error(self, error_msg: str):
        self.log_message(f"번역 오류: {error_msg}")

    # 🔥 검증 관련 메서드
    def on_verified(self, row: int, new_translation: str):
        """검증된 결과를 테이블에 반영"""
        translated_item = self.window.result_tableWidget.item(row, ColumnIndex.TRANSLATED)
        if translated_item:
            translated_item.setText(new_translation)

    def on_verify_progress(self, current: int, total: int, remaining_seconds: float):
        """검증 진행 상황 (남은 시간 포함)"""
        
        # 🔹 남은 시간 포맷팅
        if remaining_seconds < 60:
            time_str = f"{int(remaining_seconds)}초"
        elif remaining_seconds < 3600:
            minutes = int(remaining_seconds // 60)
            seconds = int(remaining_seconds % 60)
            time_str = f"{minutes}분 {seconds}초"
        else:
            hours = int(remaining_seconds // 3600)
            minutes = int((remaining_seconds % 3600) // 60)
            time_str = f"{hours}시간 {minutes}분"
        
        # 🔹 콘솔 로그
        progress_pct = (current / total) * 100
        self.log_message(f"검증 중: {current}/{total} ({progress_pct:.1f}%) - {time_str}")
        
        # 🔹 윈도우 제목 업데이트
        self.window.setWindowTitle(f"검증 중... {current}/{total} ({progress_pct:.1f}%) - {time_str}")

    def on_verify_finished(self):
        """검증 완료"""
        self._reset_verification_state()
        self.window.setWindowTitle("NWN1 번역 도구")  # 🔹 원래 제목으로 복구
        QMessageBox.information(self.window, "완료", "검증이 완료되었습니다!")
        self.log_message("검증 완료!")

    def on_verify_stopped(self):
        """검증 중지됨"""
        self._reset_verification_state()
        self.window.setWindowTitle("NWN1 번역 도구")  # 🔹 원래 제목으로 복구
        QMessageBox.information(self.window, "중지", "검증이 중지되었습니다.")
        self.log_message("검증 중지됨")

    def on_verify_error(self, error_msg: str):
        self.log_message(f"검증 오류: {error_msg}")

    def _reset_translation_state(self):
        self.is_translating = False
        self._set_ui_enabled(True)
        self.worker = None

    # 🔥 검증 상태 초기화
    def _reset_verification_state(self):
        """검증 상태 초기화"""
        self.is_verifying = False
        self._set_ui_enabled_for_verification(True)
        self.verify_worker = None

    def delete_mismatched_lines(self):
        """요구 사항에 따라 번역 내용을 교체하거나 제거합니다."""
        import re
        import configparser
        import os

        # 🔥 ini 파일에서 번역 규칙 및 설정 불러오기
        config = configparser.ConfigParser()
        rules_file = "translation_rules.ini"

        # ini 파일이 없을 경우, 기본값으로 생성
        if not os.path.exists(rules_file):
            # 🔥 기본 번역 규칙
            translation_rules = {
                r'^yes\.?$': '네.',
                r'^no\.?$': '아니요.',
                r'^yes\s+i\s+would\.?$': '네, 그렇게 하겠습니다.',
                r'^yes,\s+thank\s+you\.?$': '네, 감사합니다.',
                r'^done\.?$': '완료.',
                r'^previous$': '이전',
                r'^next$': '다음',
                r'^none\.?$': '없음.',
                r'^nothing\.?$': '아무것도 없음.',
                r'^back\.?$': '뒤로.',
                r'^close\s+journal$': '저널 닫기.',
                r'^enter\.?$': '입장.',
                r'^door\.?$': '문.',
                r'^locked\s+door\.?$': '잠긴 문.',
                r'^bench\.?$': '의자.',
                r'^evilstonedoor\.?$': '사악한 돌문.',
                r'^chest\.?$': '상자.',
                r'^waypoint\.?$': '웨이포인트.',
                r'^drow\s+wizard\.?$': '드로우 마법사.',
                r'^bookshelf\.?$': '책장.',
                r'^container\.?$': '컨테이너.',
                r'^stairs\.?$': '계단.',
                r'^ladder\.?$': '사다리.',
                r'^portal\.?$': '포탈.',
                r'^trap\.?$': '함정.',
                r'^doorway\.?$': '문.',
                r'^exit\.?$': '출구.',
            }
            
            # 🔥 ini 파일 생성
            config.add_section('TranslationRules')
            for pattern, replacement in translation_rules.items():
                config.set('TranslationRules', pattern, replacement)

            config.add_section('Settings')
            config.set('Settings', 'min_words', '1')
            config.set('Settings', 'max_words', '2')

            with open(rules_file, 'w', encoding='utf-8') as f:
                config.write(f)

            min_words = 1
            max_words = 2
        else:
            config.read(rules_file, encoding='utf-8')
            
            # 🔥 TranslationRules 섹션 확인
            if not config.has_section('TranslationRules'):
                # 섹션이 없으면 기본값으로 생성
                translation_rules = {
                    r'^yes\.?$': '네.',
                    r'^no\.?$': '아니요.',
                    r'^yes\s+i\s+would\.?$': '네, 그렇게 하겠습니다.',
                    r'^yes,\s+thank\s+you\.?$': '네, 감사합니다.',
                    r'^done\.?$': '완료.',
                    r'^previous$': '이전',
                    r'^next$': '다음',
                    r'^none\.?$': '없음.',
                    r'^nothing\.?$': '아무것도 없음.',
                    r'^back\.?$': '뒤로.',
                    r'^close\s+journal$': '저널 닫기.',
                    r'^enter\.?$': '입장.',
                    r'^door\.?$': '문.',
                    r'^locked\s+door\.?$': '잠긴 문.',
                    r'^bench\.?$': '의자.',
                    r'^evilstonedoor\.?$': '사악한 돌문.',
                    r'^chest\.?$': '상자.',
                    r'^waypoint\.?$': '웨이포인트.',
                    r'^drow\s+wizard\.?$': '드로우 마법사.',
                    r'^bookshelf\.?$': '책장.',
                    r'^container\.?$': '컨테이너.',
                    r'^stairs\.?$': '계단.',
                    r'^ladder\.?$': '사다리.',
                    r'^portal\.?$': '포탈.',
                    r'^trap\.?$': '함정.',
                    r'^doorway\.?$': '문.',
                    r'^exit\.?$': '출구.',
                }
                config.add_section('TranslationRules')
                for pattern, replacement in translation_rules.items():
                    config.set('TranslationRules', pattern, replacement)

            # 🔥 Settings 섹션 확인
            if not config.has_section('Settings'):
                config.add_section('Settings')
                config.set('Settings', 'min_words', '1')
                config.set('Settings', 'max_words', '2')

            # 🔥 min_words, max_words 키 확인
            if not config.has_option('Settings', 'min_words'):
                config.set('Settings', 'min_words', '1')
            if not config.has_option('Settings', 'max_words'):
                config.set('Settings', 'max_words', '2')

            # 🔥 값 불러오기
            translation_rules = dict(config.items('TranslationRules'))
            min_words = config.getint('Settings', 'min_words')
            max_words = config.getint('Settings', 'max_words')

            # 🔥 ini 파일 다시 저장 (필요 시 섹션/키 추가됨)
            with open(rules_file, 'w', encoding='utf-8') as f:
                config.write(f)

        row_count = self.window.result_tableWidget.rowCount()
        updated_count = 0

        for row in range(row_count):
            # 원문과 번역 내용 가져오기
            original_item = self.window.result_tableWidget.item(row, ColumnIndex.ORIGINAL)
            translated_item = self.window.result_tableWidget.item(row, ColumnIndex.TRANSLATED)

            if not original_item or not translated_item:
                continue

            original_text = original_item.text()
            translated_text = translated_item.text()

            # 🔥 이미 교체되어 있으면 건너뜀
            if translated_text.strip() in translation_rules.values():
                continue

            # 🔥 단어 수 조건 검사
            words = re.findall(r'\b[a-zA-Z]+\b', original_text)
            if min_words <= len(words) <= max_words:
                if re.search(r'[a-zA-Z]', translated_text) and not re.search(r'[가-힣]', translated_text):
                    # 번역이 영어면 건너뜀
                    continue
                # 아니라면 영어로 유지
                translated_item.setText(original_text)
                updated_count += 1
                print(f"[LOG] Row {row}: 단어 {len(words)}개 → 영어 유지: '{original_text}'")
                continue

            # 🔥 특정 문구 교체
            matched_rule = False
            for pattern, replacement in translation_rules.items():
                # 🔥 (?i) 접두사 자동 추가자 무시)
                full_pattern = f"(?i){pattern}"
                if re.match(full_pattern, original_text.strip(), re.IGNORECASE):
                    translated_item.setText(replacement)
                    updated_count += 1
                    print(f"[LOG] Row {row}: '{original_text}' → '{replacement}' (특정 문구 교체)")
                    matched_rule = True
                    break
            if matched_rule:
                continue

            # 🔥 <> 밖에 영문자(a-zA-Z)가 하나도 없으면 원문을 그대로 번역란에 입력
            text_without_tags = re.sub(r'<[^>]+>', '', original_text)
            if not re.search(r'[a-zA-Z]', text_without_tags):
                translated_item.setText(original_text)
                updated_count += 1
                print(f"[LOG] Row {row}: 영문자 없음 → 원문 입력: '{original_text}'")
                continue

            # 🔥 원본에 <>가 있는데 번역에 <>가 없으면 제거
            original_has_tags = '<' in original_text and '>' in original_text
            translated_has_tags = '<' in translated_text and '>' in translated_text

            if original_has_tags and not translated_has_tags:
                if translated_text.strip():  # 번역이 비어있지 않으면 제거
                    translated_item.setText("")
                    updated_count += 1
                    print(f"[LOG] Row {row}: 원본에 <> 있음, 번역에 <> 없음 → 제거: '{translated_text}'")
                continue

            # 🔥 원본에 <>가 없는데 번역에 <>가 있으면 제거
            if not original_has_tags and translated_has_tags:
                if translated_text.strip():  # 번역이 비어있지 않으면 제거
                    translated_item.setText("")
                    updated_count += 1
                    print(f"[LOG] Row {row}: 원본에 <> 없음, 번역에 <> 있음 → 제거: '{translated_text}'")
                continue

        self.log_message(f"번역 내용 업데이트 완료: {updated_count}개 행이 업데이트됨")
        QMessageBox.information(self.window, "완료", f"{updated_count}개 행이 업데이트되었습니다.")

    def rebuild_json(self):
        if self.is_translating:
            QMessageBox.warning(self.window, "주의", "번역 중입니다. 완료 후 실행해주세요.")
            return

        selected_rows = self.get_selected_rows()
        if not selected_rows:
            QMessageBox.warning(self.window, "주의", "선택된 행이 없습니다.")
            return

        if not self.target_dir:
            QMessageBox.warning(self.window, "주의", "폴더를 선택해주세요.")
            return

        csv_path = os.path.join(self.target_dir, 'trans.csv')

        try:
            with open(csv_path, 'w', encoding='utf-8-sig', newline='') as f:
                writer = csv.writer(f)
                writer.writerow(CSV_HEADERS)

                for row in selected_rows:
                    writer.writerow([
                        self.window.result_tableWidget.item(row, ColumnIndex.FILE).text() if self.window.result_tableWidget.item(row, ColumnIndex.FILE) else "",
                        self.window.result_tableWidget.item(row, ColumnIndex.KEYPATH).text() if self.window.result_tableWidget.item(row, ColumnIndex.KEYPATH) else "",
                        self.window.result_tableWidget.item(row, ColumnIndex.ORIGINAL).text() if self.window.result_tableWidget.item(row, ColumnIndex.ORIGINAL) else "",
                        self.window.result_tableWidget.item(row, ColumnIndex.TRANSLATED).text() if self.window.result_tableWidget.item(row, ColumnIndex.TRANSLATED) else ""
                    ])
            self.log_message(f"CSV 저장 완료: {csv_path}")
        except Exception as e:
            QMessageBox.critical(self.window, "오류", f"CSV 저장 실패: {e}")
            return

        file_groups = {}
        for row in selected_rows:
            file_item = self.window.result_tableWidget.item(row, ColumnIndex.FILE)
            key_item = self.window.result_tableWidget.item(row, ColumnIndex.KEYPATH)
            trans_item = self.window.result_tableWidget.item(row, ColumnIndex.TRANSLATED)

            if file_item and key_item and trans_item and trans_item.text().strip():
                filename = file_item.text()
                file_groups.setdefault(filename, []).append({
                    'KeyPath': key_item.text(),
                    'Translated': trans_item.text()
                })

        if not file_groups:
            QMessageBox.warning(self.window, "주의", "번역된 내용이 없습니다.")
            return

        applied_count = 0
        for filename, items in file_groups.items():
            file_path = os.path.join(self.target_dir, filename)
            if not os.path.exists(file_path):
                self.log_message(f"⚠️ 파일 없음: {file_path}")
                continue

            try:
                content = None
                # UTF-8로 먼저 시도
                try:
                    with open(file_path, 'r', encoding='utf-8') as f: # <- 수정됨
                        content = json.load(f)
                        self.log_message(f"DEBUG_REBUILD_LOAD: Loaded {filename} as UTF-8") # 디버깅용
                except UnicodeDecodeError:
                    self.log_message(f"INFO_REBUILD_LOAD: UTF-8 failed for {filename}, trying CP949")
                    try:
                        # UTF-8 실패 시 CP949 (한국어 윈도우 기본 인코딩)로 시도
                        with open(file_path, 'r', encoding='cp949') as f: # <- 수정됨
                            content = json.load(f)
                            self.log_message(f"DEBUG_REBUILD_LOAD: Loaded {filename} as CP949") # 디버깅용
                    except UnicodeDecodeError:
                        self.log_message(f"INFO_REBUILD_LOAD: CP949 failed for {filename}, trying EUC-KR")
                        try:
                            # 필요 시 EUC-KR 등 다른 인코딩도 시도 가능
                            with open(file_path, 'r', encoding='euc_kr') as f: # <- 수정됨
                                content = json.load(f)
                                self.log_message(f"DEBUG_REBUILD_LOAD: Loaded {filename} as EUC-KR") # 디버깅용
                        except Exception as e2:
                            raise e2 # 모든 인코딩 시도 실패, 최종 예외 발생
                    except Exception as e1:
                        raise e1 # CP949 시도 중 다른 오류 발생
                except Exception as e0:
                    raise e0 # UTF-8 시도 중 다른 오류 발생

                # content가 성공적으로 로드되었을 경우에만 번역 적용 로직 실행
                if content is not None:
                    change_count = 0
                    self.log_message(f"INFO_FILE_PROCESSING: Processing file {filename}, total items to process: {len(items)}") # 디버깅: 파일 처리 시작
                    for item in items:
                        path = item['KeyPath']
                        translated_text = item['Translated']

                        # 경로 분리 로직 수정 시작
                        # 예: "Creature List.value[0].ItemList.value[0].DescIdentified.value.0"
                        # -> ["Creature List", "value", "0", "ItemList", "value", "0", "DescIdentified", "value", "0"] 로 분리
                        parts = path.split('.')
                        keys = []
                        for part in parts:
                            # part 내에서 [INDEX] 를 분리
                            # re.split을 사용하여 [로 분리하고, 첫 번째는 키, 이후는 [인덱스]
                            sub_parts = re.split(r'(\[[0-9]+\])', part)
                            # sub_parts 예: ['value', '[0]', '', '[1]'] 또는 ['Creature List']
                            for sp in sub_parts:
                                if sp: # 빈 문자열 제외
                                    if sp.startswith('[') and sp.endswith(']'):
                                        # 인덱스 부분 [0] -> 0
                                        keys.append(sp[1:-1]) # [] 제거
                                    else:
                                        # 키 부분
                                        keys.append(sp)

                        self.log_message(f"DEBUG_PATH_SPLIT: Path '{path}' -> Keys {keys}") # 디버깅용

                        try:
                            target = content
                            # 마지막 키를 제외한 경로 탐색
                            for k_idx, k in enumerate(keys[:-1]):
                                if k.isdigit(): # 인덱스 문자열인지 확인
                                    idx = int(k)
                                    self.log_message(f"  DEBUG_NAVIGATE_LIST: Accessing index {idx} in target (type: {type(target)})") # 디버깅: 리스트 접근
                                    target = target[idx]
                                else: # 키 이름
                                    self.log_message(f"  DEBUG_NAVIGATE_DICT: Accessing key '{k}' in target (type: {type(target)})") # 디버깅: 딕셔너리 접근
                                    target = target[k]

                            # 마지막 키로 값 변경
                            last_key = keys[-1]
                            if last_key.isdigit():
                                final_idx = int(last_key)
                                self.log_message(f"  DEBUG_CHANGE_VALUE: Setting target[{final_idx}] = '{translated_text[:30]}...'") # 디버깅: 값 변경
                                target[final_idx] = translated_text
                            else:
                                self.log_message(f"  DEBUG_CHANGE_VALUE: Setting target['{last_key}'] = '{translated_text[:30]}...'") # 디버깅: 값 변경
                                target[last_key] = translated_text
                            change_count += 1
                            self.log_message(f"  DEBUG_CHANGE_SUCCESS: Incremented change_count to {change_count}") # 디버깅: 성공
                        except (KeyError, IndexError, TypeError) as e:
                            self.log_message(f"⚠️ 경로 오류 ({path}, Keys: {keys}): {e}")
                            continue # 다음 항목으로 넘어감

                    self.log_message(f"INFO_FILE_SUMMARY: File {filename}, processed items: {len(items)}, successful changes: {change_count}") # 디버깅: 파일 처리 요약
                    if change_count > 0:
                        with open(file_path, 'w', encoding='utf-8') as f:
                            json.dump(content, f, ensure_ascii=False, indent=4)
                        self.log_message(f"✅ {filename}: {change_count}개 적용, 파일 저장 성공")
                        applied_count += change_count
                    else:
                        self.log_message(f"ℹ️ {filename}: 변경 사항 없음, 저장 생략")

            except Exception as e:
                self.log_message(f"❌ {filename} 처리 에러: {e}")

        QMessageBox.information(self.window, "완료", f"총 {applied_count}개 번역 적용 완료!")
        self.log_message("✨ 모든 작업 종료.")