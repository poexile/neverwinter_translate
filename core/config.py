"""설정 관리 (INI 파일)"""

import sys
import os
import configparser

class ConfigManager:
    """INI 파일 설정 관리"""
    
    def __init__(self, app_name: str = None):
        self.config = configparser.ConfigParser()
        self.app_name = app_name or self._get_app_name()
        self.ini_path = self._get_ini_path()
        self.config.read(self.ini_path, encoding='utf-8')
    
    def _get_app_name(self) -> str:
        """실행 파일명에서 앱 이름 추출"""
        script_path = getattr(sys.modules['__main__'], '__file__', sys.executable)
        return os.path.splitext(os.path.basename(script_path))[0]
    
    def _get_ini_path(self) -> str:
        """INI 파일 경로 반환"""
        script_dir = os.path.dirname(os.path.abspath(
            getattr(sys.modules['__main__'], '__file__', sys.executable)
        ))
        return os.path.join(script_dir, f"{self.app_name}.ini")
    
    def get(self, section: str, key: str, fallback=None):
        """설정 읽기"""
        try:
            return self.config.get(section, key)
        except (configparser.NoSectionError, configparser.NoOptionError):
            return fallback
    
    def set(self, section: str, key: str, value: str):
        """설정 저장 (메모리)"""
        if not self.config.has_section(section):
            self.config.add_section(section)
        self.config.set(section, key, value)
    
    def save(self):
        """INI 파일에 저장"""
        os.makedirs(os.path.dirname(self.ini_path), exist_ok=True)
        with open(self.ini_path, 'w', encoding='utf-8') as f:
            self.config.write(f)
    
    def get_ini_path(self) -> str:
        """INI 파일 경로 반환"""
        return self.ini_path