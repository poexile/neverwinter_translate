# -*- coding: utf-8 -*-
"""메인 윈도우 클래스"""

import os
import json
import csv
import re
from PyQt6.QtWidgets import (
    QFileDialog, QMessageBox, QHeaderView, QApplication, QAbstractItemView
)
from PyQt6.QtCore import Qt
from core.config import ConfigManager
from core.translator import OllamaTranslator
from core.workers import TranslateWorker, StopWorker, VerifyWorker
from core.models import DataTableModel
from utils.constants import DEFAULT_SYSTEM_PROMPT, CSV_HEADERS
from windows.controllers.rule_processor import RuleProcessor
from PyQt6.QtGui import QStandardItemModel

class JsonTransTool:
    """메인 윈도우 클래스"""
    
    def __init__(self, ui_class, form_class):
        class MainWindow(ui_class, form_class):
            pass
        
        self.window = MainWindow()
        self.window.setupUi(self.window)
        
        self.rule_processor = RuleProcessor(main_window=self.window)
        
        self._bind_methods()
        
        # 설정 관리자 초기화
        self.config = ConfigManager()
        self.target_dir = ""
        self.current_data = []
        self.translator = None
        self.all_checked = True
        self.is_translating = False
        self.worker = None
        self.stop_worker = None
        self.model = None
        
        # 🔥 검증 관련 변수 추가
        self.is_verifying = False
        self.verify_worker = None
        
        self.model = QStandardItemModel(0, 5) 
        self.setup_table(self.model)
        
        # 버튼 연결
        self._connect_signals()
        
        # 헤더 클릭 시 전체 선택/해제
        self.window.result_tableView.horizontalHeader().sectionClicked.connect(self.on_header_clicked)
        self.window.result_tableView.clicked.connect(self.on_original_clicked) 
        
        self.load_settings()
        
        self.refresh_models()
        
        self.log_message(f"프로그램 준비 완료. (INI: {self.config.get_ini_path()})")

    def on_original_clicked(self, index):
        """Original 열 클릭 시 클립보드에 복사"""
        if index.column() == 3:  # Original 열
            original_text = self.model._data[index.row()]['Original']
            clipboard = QApplication.clipboard()
            clipboard.setText(original_text)
            self.log_message(f"Original 텍스트 클립보드에 복사됨: {original_text[:50]}...")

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
        self.window.verify_translations = self.verify_translations
        self.window.on_stop_status = self.on_stop_status
        self.window.on_stop_finished = self.on_stop_finished
        self.window.on_translated = self.on_translated
        self.window.on_translate_progress = self.on_translate_progress
        self.window.on_translate_finished = self.on_translate_finished
        self.window.on_translate_stopped = self.on_translate_stopped
        self.window.on_translate_error = self.on_translate_error
        self.window.on_verified = self.on_verified
        self.window.on_verify_progress = self.on_verify_progress
        self.window.on_verify_finished = self.on_verify_finished
        self.window.on_verify_stopped = self.on_verify_stopped
        self.window.on_verify_error = self.on_verify_error
        self.window._reset_translation_state = self._reset_translation_state
        self.window._reset_verification_state = self._reset_verification_state
        self.window.rebuild_json = self.rebuild_json
        self.window._connect_signals = self._connect_signals
        self.window._set_ui_enabled = self._set_ui_enabled
        self.window._set_ui_enabled_for_verification = self._set_ui_enabled_for_verification
        self.window.populate_table = self.populate_table
        self.window.stop_verification_or_translation = self.stop_verification_or_translation
    
    def show(self):
        """윈도우 표시"""
        self.window.show()
    
    def setup_table(self, model):
        labels = ["선택", "File", "KeyPath", "Original", "Translated"] # 예시 문구
        model.setHorizontalHeaderLabels(labels)
        # self.window.result_tableView.setModel(model)  # 🔥 이미 설정됨
        
        self.window.result_tableView.setEditTriggers(QAbstractItemView.EditTrigger.DoubleClicked)
        
        header = self.window.result_tableView.horizontalHeader()

        self.window.result_tableView.setColumnWidth(0, 80)
        self.window.result_tableView.setColumnWidth(1, 100)
        self.window.result_tableView.setColumnWidth(2, 200)
        
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        
        header.setStretchLastSection(True)

    def on_cell_clicked(self, index):
        """셀 클릭 시 Original 값 클립보드에 복사"""
        if index.column() == 3:  # Original 열
            original_text = self.model._data[index.row()]['Original']
            clipboard = QApplication.clipboard()
            clipboard.setText(original_text)
            self.log_message(f"Original 텍스트 클립보드에 복사됨: {original_text[:100]}...")

    def on_header_clicked(self, logical_index: int):
        if logical_index == 0:  # 체크박스 열
            import time
            # 🔥 0.3초 이내에 다시 클릭되지 않도록
            if hasattr(self, '_last_header_click_time'):
                if time.time() - self._last_header_click_time < 0.3:
                    return
            self._last_header_click_time = time.time()
            
            self.all_checked = not self.all_checked
            self.model.toggle_all_checkboxes(self.all_checked)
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

        folder = QFileDialog.getExistingDirectory(self.window, "폴더 선택", initial_path)  # 🔥 수정됨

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
                
                # 🔥 text 키가 있는 경우, 그 value를 추출
                if k.lower() == "text" and isinstance(v, str) and v.strip():
                    text_val = v.strip()
                    if "_" not in text_val or " " in text_val:
                        data_list.append({
                            'File': filename,
                            'KeyPath': new_path,  # 예: .text, [0].text 등
                            'Original': text_val,
                            'Translated': ''
                        })
                else:
                    self.find_strings(v, new_path, data_list, filename)

        elif isinstance(obj, list):
            for i, v in enumerate(obj):
                new_path = f"{path}[{i}]"
                self.find_strings(v, new_path, data_list, filename)

        elif isinstance(obj, str) and obj.strip():
            text_val = obj.strip()
            
            if "_" in text_val and " " not in text_val: 
                return
            
            is_valid_path = (
                ".value" in path and 
                (re.search(r'(\d+)$', path) or re.search(r'(Name|Text|Description|Comment|Tag)', path))
            )

            if is_valid_path:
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

        json_files = [f for f in os.listdir(self.target_dir) if f.endswith('.json')]
        for fname in json_files:
            self.log_message(f"JSON 분석 중: {fname}")
            file_path = os.path.join(self.target_dir, fname)

            content = None
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = json.load(f)
            except UnicodeDecodeError:
                self.log_message(f"UTF-8 실패, CP949로 재시도: {fname}")
                try:
                    with open(file_path, 'r', encoding='cp949') as f:
                        content = json.load(f)
                except UnicodeDecodeError:
                    self.log_message(f"EUC-KR로 재시도: {fname}")
                    try:
                        with open(file_path, 'r', encoding='euc_kr') as f:
                            content = json.load(f)
                    except Exception as e2:
                        self.log_message(f"모든 인코딩 실패 ({fname}): {e2}")
                        continue
            except json.JSONDecodeError as e:
                self.log_message(f"JSON 파싱 오류 ({fname}): {e}")
                continue
            except Exception as e:
                self.log_message(f"기타 오류 ({fname}): {e}")
                continue

            if content is not None:
                self.find_strings(content, "", all_data, fname)
            else:
                self.log_message(f"모든 인코딩 시도 실패로 인해 건너뜀: {fname}")
        
        self.populate_table(all_data)
        QMessageBox.information(self.window, "완료", f"{len(all_data)}개 문장 추출 완료!")

    def populate_table(self, data_list):
        # 🔥 모델 생성 및 테이블뷰에 설정
        self.model = DataTableModel(data_list)
        self.window.model = self.model  # 🔥 window 인스턴스에도 바인딩
        self.window.result_tableView.setModel(self.model)
        self.log_message(f"테이블 업데이트 완료: {len(data_list)}행")

    def load_csv(self):
        if self.is_translating:
            QMessageBox.warning(self.window, "주의", "번역 중입니다. 완료 후 실행해주세요.")
            return

        default_dir = self.window.folderPath_lineEdit.text()
        if not default_dir or not os.path.isdir(default_dir):
            default_dir = ""

        csv_path, _ = QFileDialog.getOpenFileName(
            self.window, 
            "CSV 파일 선택", 
            default_dir, 
            "CSV Files (*.csv);;All Files (*)"
        )

        if not csv_path:
            return

        data_list = []
        try:
            with open(csv_path, 'r', encoding='utf-8-sig', newline='') as f:
                reader = csv.DictReader(f)
                if reader.fieldnames:
                    reader.fieldnames = [name.strip() for name in reader.fieldnames]
                
                required_fields = ['File', 'KeyPath', 'Original']
                if all(field in reader.fieldnames for field in required_fields):
                    for row in reader:
                        data_list.append({
                            'File': row.get('File', '').strip(),
                            'KeyPath': row.get('KeyPath', '').strip(),
                            'Original': row.get('Original', '').strip(),
                            'Translated': row.get('Translated', '').strip() if 'Translated' in row else ''
                        })
                else:
                    f.seek(0)
                    raw_reader = csv.reader(f)
                    rows = list(raw_reader)
                    
                    if len(rows) > 1:
                        for row in rows[1:]:
                            if len(row) >= 3:
                                data_list.append({
                                    'File': row[0].strip(),
                                    'KeyPath': row[1].strip(),
                                    'Original': row[2].strip(),
                                    'Translated': row[3].strip() if len(row) > 3 else ""
                                })

            if not data_list:
                QMessageBox.information(self.window, "정보", "불러올 데이터가 없거나 형식이 맞지 않습니다.")
                return

            self.populate_table(data_list)
            self.log_message(f"CSV 로드 완료: {len(data_list)}행 ({os.path.basename(csv_path)})")
            QMessageBox.information(self.window, "완료", f"{len(data_list)}개 행을 성공적으로 불러왔습니다.")

        except Exception as e:
            self.log_message(f"CSV 로드 오류: {str(e)}")
            QMessageBox.critical(self.window, "오류", f"CSV 파일을 읽는 중 오류가 발생했습니다:\n{e}")

    def get_selected_rows(self) -> list:
        # 🔥 선택된 행 인덱스 반환
        selected_rows = []
        selection_model = self.window.result_tableView.selectionModel()
        if selection_model.hasSelection():
            for index in selection_model.selectedRows():
                selected_rows.append(index.row())
        else:
            # 전체 체크된 행만 반환
            for row in range(self.model.rowCount()):
                if self.model.checked_states[row]:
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
            original_text = self.model._data[row]['Original']
            translated_text = self.model._data[row]['Translated']
            
            if original_text.strip():
                if not translated_text.strip():
                    texts_to_translate.append(original_text)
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

    def verify_translations(self):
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

        translator = OllamaTranslator(
            model=model,
            host="http://localhost:11434",
            system_prompt=system_prompt
        )

        texts_to_verify = []
        rows_to_update = []

        for row in selected_rows:
            original_text = self.model._data[row]['Original']
            current_translation = self.model._data[row]['Translated']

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
            f"선택된 {len(selected_rows)}개 행 중\n{len(texts_to_verify)}개 문장을 검증합니다.\n습니까?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )

        if reply != QMessageBox.StandardButton.Yes:
            return

        self.is_verifying = True
        self._set_ui_enabled_for_verification(False)

        self.verify_worker = VerifyWorker(rows_to_update, texts_to_verify, rows_to_update, translator)
        self.verify_worker.verified.connect(self.on_verified)
        self.verify_worker.progress.connect(self.on_verify_progress)
        self.verify_worker.finished.connect(self.on_verify_finished)
        self.verify_worker.stopped.connect(self.on_verify_stopped)
        self.verify_worker.error.connect(self.on_verify_error)
        self.verify_worker.start()

    def stop_verification_or_translation(self):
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
        self.window.delLine_pushButton.clicked.connect(self.rule_processor.delete_mismatched_lines)
        self.window.verification_pushButton.clicked.connect(self.verify_translations)
        self.window.allStop_pushButton.clicked.connect(self.stop_verification_or_translation)
        self.window.allStop_pushButton.setEnabled(False)
        self.window.saveCSV_pushButton.clicked.connect(self.save_current_table_to_csv)
        self.window.option_pushButton.clicked.connect(self.open_translation_rules)
        self.window.result_tableView.horizontalHeader().sectionClicked.connect(self.on_header_clicked)
        self.window.result_tableView.clicked.connect(self.on_original_clicked)

    def open_translation_rules(self):
        """translation_rules.ini 파일을 메모장으로 열기"""
        import subprocess
        import os
        
        ini_path = os.path.join(os.getcwd(), "translation_rules.ini")
        
        if os.path.exists(ini_path):
            try:
                subprocess.run(["notepad", ini_path], check=True)
                self.log_message(f"translation_rules.ini 열기 성공: {ini_path}")
            except Exception as e:
                self.log_message(f"translation_rules.ini 열기 실패: {e}")
                QMessageBox.critical(self.window, "오류", f"translation_rules.ini 파일을 열 수 없습니다:\n{e}")
        else:
            self.log_message(f"translation_rules.ini 파일이 존재하지 않음: {ini_path}")
            QMessageBox.warning(self.window, "경고", "translation_rules.ini 파일이 없습니다.")

    def save_current_table_to_csv(self):
        if not self.target_dir:
            QMessageBox.warning(self.window, "주의", "먼저 폴더를 선택해주세요.")
            return

        initial_path = os.path.join(self.target_dir, "trans.csv")
        csv_path, _ = QFileDialog.getSaveFileName(
            self.window,
            "CSV 저장",
            initial_path,
            "CSV Files (*.csv);;All Files (*)"
        )

        if not csv_path:
            return

        try:
            with open(csv_path, 'w', encoding='utf-8-sig', newline='') as f:
                writer = csv.writer(f)
                writer.writerow(CSV_HEADERS)

                for row in range(self.model.rowCount()):
                    row_data = [
                        self.model._data[row]['File'],
                        self.model._data[row]['KeyPath'],
                        self.model._data[row]['Original'],
                        self.model._data[row]['Translated']
                    ]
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

    def _set_ui_enabled_for_verification(self, enabled: bool):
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
        # 🔥 해당 행으로 자동 스크롤 (맨 위로 올림)
        index = self.model.index(row, 4)

        # 🔥 모델 업데이트
        self.model.setData(index, translated_text, Qt.ItemDataRole.EditRole)
        
        # 🔥 콘솔에 번역된 행 정보 출력
        original_text = self.model._data[row]['Original']
        self.log_message(f"번역 완료 - Row {row}: '{original_text}' -> '{translated_text}'")
        self.window.result_tableView.scrollTo(index, QAbstractItemView.ScrollHint.EnsureVisible)
        

    def on_translate_progress(self, current: int, total: int, remaining_seconds: float):
        progress_pct = (current / total) * 100
        time_str = self._format_time(remaining_seconds)
        self.log_message(f"번역 중: {current}/{total} ({progress_pct:.1f}%) - {time_str}")
        self.window.setWindowTitle(f"번역 중... {current}/{total} ({progress_pct:.1f}%) - {time_str}")

    def on_translate_finished(self):
        self._reset_translation_state()
        self.window.setWindowTitle("NWN1 번역 도구")
        QMessageBox.information(self.window, "완료", "번역이 완료되었습니다!")
        self.log_message("번역 완료!")
        # 🔥 번역 완료 후 빈칸이 있는 첫 번째 행으로 이동
        for row in range(self.model.rowCount()):
            if not self.model._data[row]['Translated'].strip():  # 빈칸이면
                index = self.model.index(row, 4)
                self.window.result_tableView.scrollTo(index, QAbstractItemView.ScrollHint.EnsureVisible)
                break  # 첫 번째 빈칸 행으로만 이동

    def on_translate_stopped(self):
        self._reset_translation_state()
        self.window.setWindowTitle("NWN1 번역 도구")
        QMessageBox.information(self.window, "중지", "번역이 중지되었습니다.\n지금까지 번역된 내용은 저장됩니다.")
        self.log_message("번역 중지됨")

    def on_translate_error(self, error_msg: str):
        self.log_message(f"번역 오류: {error_msg}")

    def on_verified(self, row: int, new_translation: str):
        index = self.model.index(row, 4)
        self.model.setData(index, new_translation, Qt.ItemDataRole.EditRole)

    def on_verify_progress(self, current: int, total: int, remaining_seconds: float):
        progress_pct = (current / total) * 100
        time_str = self._format_time(remaining_seconds)
        self.log_message(f"검증 중: {current}/{total} ({progress_pct:.1f}%) - {time_str}")
        self.window.setWindowTitle(f"검증 중... {current}/{total} ({progress_pct:.1f}%) - {time_str}")

    def on_verify_finished(self):
        self._reset_verification_state()
        self.window.setWindowTitle("NWN1 번역 도구")
        QMessageBox.information(self.window, "완료", "검증이 완료되었습니다!")
        self.log_message("검증 완료!")

    def on_verify_stopped(self):
        self._reset_verification_state()
        self.window.setWindowTitle("NWN1 번역 도구")
        QMessageBox.information(self.window, "중지", "검증이 중지되었습니다.")
        self.log_message("검증 중지됨")

    def on_verify_error(self, error_msg: str):
        self.log_message(f"검증 오류: {error_msg}")

    def _format_time(self, seconds: float) -> str:
        if seconds < 60:
            return f"{int(seconds)}초"
        elif seconds < 3600:
            minutes = int(seconds // 60)
            secs = int(seconds % 60)
            return f"{minutes}분 {secs}초"
        else:
            hours = int(seconds // 3600)
            minutes = int((seconds % 3600) // 60)
            return f"{hours}시간 {minutes}분"

    def _reset_translation_state(self):
        self.is_translating = False
        self._set_ui_enabled(True)
        self.worker = None

    def _reset_verification_state(self):
        self.is_verifying = False
        self._set_ui_enabled_for_verification(True)
        self.verify_worker = None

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
                        self.model._data[row]['File'],
                        self.model._data[row]['KeyPath'],
                        self.model._data[row]['Original'],
                        self.model._data[row]['Translated']
                    ])
            self.log_message(f"CSV 저장 완료: {csv_path}")
        except Exception as e:
            QMessageBox.critical(self.window, "오류", f"CSV 저장 실패: {e}")
            return

        file_groups = {}
        for row in selected_rows:
            filename = self.model._data[row]['File']
            file_groups.setdefault(filename, []).append({
                'KeyPath': self.model._data[row]['KeyPath'],
                'Translated': self.model._data[row]['Translated']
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
                try:
                    with open(file_path, 'r', encoding='utf-8') as f:
                        content = json.load(f)
                except UnicodeDecodeError:
                    try:
                        with open(file_path, 'r', encoding='cp949') as f:
                            content = json.load(f)
                    except UnicodeDecodeError:
                        with open(file_path, 'r', encoding='euc_kr') as f:
                            content = json.load(f)
                except Exception as e0:
                    raise e0

                if content is not None:
                    change_count = 0
                    for item in items:
                        path = item['KeyPath']
                        translated_text = item['Translated']

                        parts = path.split('.')
                        keys = []
                        for part in parts:
                            sub_parts = re.split(r'(\[[0-9]+\])', part)
                            for sp in sub_parts:
                                if sp:
                                    if sp.startswith('[') and sp.endswith(']'):
                                        keys.append(sp[1:-1])
                                    else:
                                        keys.append(sp)

                        try:
                            target = content
                            for k_idx, k in enumerate(keys[:-1]):
                                if k.isdigit():
                                    idx = int(k)
                                    target = target[idx]
                                else:
                                    target = target[k]

                            last_key = keys[-1]

                            if isinstance(target, dict) and last_key == "value":
                                if isinstance(target["value"], dict):
                                    target["value"].clear()
                                    target["value"]["0"] = translated_text
                                else:
                                    target["value"] = translated_text
                            elif last_key.isdigit():
                                final_idx = int(last_key)
                                if isinstance(target, dict):
                                    target[str(final_idx)] = translated_text
                                else:
                                    target[final_idx] = translated_text
                            else:
                                target[last_key] = translated_text
                            change_count += 1
                        except (KeyError, IndexError, TypeError) as e:
                            self.log_message(f"⚠️ 경로 오류 ({path}, Keys: {keys}): {e}")
                            continue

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