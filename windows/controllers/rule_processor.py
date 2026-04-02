import configparser
import os
import re
from PyQt6.QtWidgets import QMessageBox


class RuleProcessor:
    def __init__(self, main_window):
        self.main_window = main_window
        self.rules_file = "translation_rules.ini"
        self.translation_rules = {}
        self.min_words = 1
        self.max_words = 2
        self.load_rules()
        
    def log_message(self, message: str):
        """로그 메시지 출력 (콘솔)"""
        print(f"[LOG] {message}")

    def get_default_rules(self):
        return {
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

    def load_rules(self):
        config = configparser.ConfigParser()

        if not os.path.exists(self.rules_file):
            # 기본 규칙 생성
            translation_rules = self.get_default_rules()

            config.add_section('TranslationRules')
            for pattern, replacement in translation_rules.items():
                config.set('TranslationRules', pattern, replacement)

            config.add_section('Settings')
            config.set('Settings', 'min_words', '1')
            config.set('Settings', 'max_words', '2')

            with open(self.rules_file, 'w', encoding='utf-8') as f:
                config.write(f)

            self.translation_rules = translation_rules
            self.min_words = 1
            self.max_words = 2
        else:
            config.read(self.rules_file, encoding='utf-8')

            # TranslationRules 섹션 확인
            if not config.has_section('TranslationRules'):
                config.add_section('TranslationRules')
                translation_rules = self.get_default_rules()
                for pattern, replacement in translation_rules.items():
                    config.set('TranslationRules', pattern, replacement)
            else:
                # 기존 규칙 로드
                translation_rules = dict(config.items('TranslationRules'))

            # Settings 섹션 확인
            if not config.has_section('Settings'):
                config.add_section('Settings')
                config.set('Settings', 'min_words', '1')
                config.set('Settings', 'max_words', '2')
            else:
                if not config.has_option('Settings', 'min_words'):
                    config.set('Settings', 'min_words', '1')
                if not config.has_option('Settings', 'max_words'):
                    config.set('Settings', 'max_words', '2')

            self.translation_rules = dict(config.items('TranslationRules')) if config.has_section('TranslationRules') else self.get_default_rules()
            self.min_words = config.getint('Settings', 'min_words')
            self.max_words = config.getint('Settings', 'max_words')

            # ini 파일 다시 저장 (필요 시 섹션/키 추가됨)
            with open(self.rules_file, 'w', encoding='utf-8') as f:
                config.write(f)

    def delete_mismatched_lines(self):
        """요구 사항에 따라 번역 내용을 교체하거나 제거"""
        from utils.constants import ColumnIndex

        # 🔥 ini 파일 다시 로드
        self.load_rules()

        model = self.main_window.model  # 🔥 QTableView의 모델 참조
        if not model:
            QMessageBox.information(self.main_window, "알림", "데이터가 없습니다.")
            return

        updated_count = 0
        total_rows = model.rowCount()

        for row in range(total_rows):
            original_text = model._data[row]['Original'].strip()
            translated_text = model._data[row]['Translated'].strip()

            # 1. 특정 문구 교체 (정규식 우선)
            matched = False
            for pattern, replacement in self.translation_rules.items():
                if re.match(pattern, original_text, re.IGNORECASE):
                    model._data[row]['Translated'] = replacement
                    index = model.index(row, ColumnIndex.TRANSLATED)
                    model.setData(index, replacement, 0)
                    updated_count += 1
                    matched = True
                    break
            if matched:
                continue

            # 2. 이미 교체되어 있으면 건너뜀
            if translated_text in self.translation_rules.values():
                continue

            # 3. 원문에 한글이 있다면 그대로 번역으로 자신 복사
            if re.search(r'[가-힣]', original_text):
                model._data[row]['Translated'] = original_text
                # 🔥 모델 데이터 갱신 후 UI 갱신
                index = model.index(row, ColumnIndex.TRANSLATED)
                model.setData(index, original_text, 0)
                updated_count += 1
                continue

            # 4. 번역에 한자가 포함되어 있으면 제거
            if re.search(r'[\u4e00-\u9fff]', translated_text):  # 한자 유니코드 범위
                model._data[row]['Translated'] = ""
                index = model.index(row, ColumnIndex.TRANSLATED)
                model.setData(index, "", 0)
                updated_count += 1
                continue

            # 5. 단어 수 조건 검사 (ini에서 가져오거나 기본값 1-1)
            # <> 밖의 단어만 세기 (태그 제거 후)
            text_without_tags = re.sub(r'<[^>]+>', ' ', original_text)
            # 태그 사이에 공백이 생기므로, 여러 공백을 하나로 줄임
            text_cleaned = ' '.join(text_without_tags.split())
            # 단어 추출 (a-zA-Z0-9) - 숫자도 단어로 포함
            words = re.findall(r'\b[a-zA-Z0-9]+\b', text_cleaned)

            if self.min_words <= len(words) <= self.max_words:
                # 번역이 비어 있거나, 번역에 한글이 없으면 원문 유지
                if not translated_text.strip() or not re.search(r'[가-힣]', translated_text):
                    model._data[row]['Translated'] = original_text
                    index = model.index(row, ColumnIndex.TRANSLATED)
                    model.setData(index, original_text, 0)
                    updated_count += 1
                    continue

            # 6. <> 밖에 영문자(a-zA-Z0-9)가 하나도 없으면 원문을 그대로 번역란에 입력
            if not re.search(r'[a-zA-Z0-9]', text_without_tags):
                model._data[row]['Translated'] = original_text
                index = model.index(row, ColumnIndex.TRANSLATED)
                model.setData(index, original_text, 0)
                updated_count += 1
                continue

            # 7. 원본에 <>가 있는데 번역에 <>가 없으면 제거
            original_has_tags = '<' in original_text and '>' in original_text
            translated_has_tags = '<' in translated_text and '>' in translated_text

            if original_has_tags and not translated_has_tags:
                if translated_text.strip():
                    model._data[row]['Translated'] = ""
                    index = model.index(row, ColumnIndex.TRANSLATED)
                    model.setData(index, "", 0)
                    updated_count += 1
                    continue

            # 8. 원본에 <>가 없는데 번역에 <>가 있으면 제거
            if not original_has_tags and translated_has_tags:
                if translated_text.strip():
                    model._data[row]['Translated'] = ""
                    index = model.index(row, ColumnIndex.TRANSLATED)
                    model.setData(index, "", 0)
                    updated_count += 1
                    continue

        self.log_message(f"번역 내용 업데이트 완료: {updated_count}개 행이 처리됨")
        QMessageBox.information(self.main_window, "완료", f"{updated_count}개 행이 업데이트되었습니다.")