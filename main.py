import sys
import os
import ctypes
import argparse
from PyQt6.QtWidgets import QApplication
from PyQt6 import uic
from PyQt6.QtGui import QIcon

os.environ["QT_LOGGING_RULES"] = "qt.qpa.fonts=none"

def is_console_available():
    # 윈도우에서 콘솔 창이 할당되어 있는지 확인
    return ctypes.windll.kernel32.GetConsoleWindow() != 0

# ==================== 리소스 경로 헬퍼 ====================
def resource_path(relative_path: str) -> str:
    """PyInstaller 실행 시 리소스 경로 처리"""
    try:
        base_path = sys._MEIPASS  # type: ignore[attr-defined]
    except AttributeError:
        base_path = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base_path, relative_path)


# ==================== 에셋 경로 ====================
ASSETS = {
    "ui": resource_path("assets/form.ui"),
    "icon": resource_path("assets/trans.ico"),
}


# ==================== 콘솔 출력 제어 ====================
def setup_console_output(console_arg: bool):
    """
    콘솔 출력 설정
    - console_arg: -c 옵션 여부
    - ini 파일의 console 설정 반영
    """
    import configparser
    
    # -c 옵션이 있으면 무조건 콘솔 출력 활성화
    if console_arg:
        enable_console_output()
        return
    
    # ini 파일에서 console 설정 확인
    config = configparser.ConfigParser()
    ini_path = "translation_rules.ini"
    
    if os.path.exists(ini_path):
        config.read(ini_path, encoding='utf-8')
        console_setting = config.get('Settings', 'console', fallback='0')
        
        if console_setting == '0':
            # 콘솔 출력 비활성화
            disable_console_output()
        else:
            # 콘솔 출력 활성화
            enable_console_output()
    else:
        # ini 파일이 없으면 콘솔 출력 비활성화 (기본값)
        disable_console_output()


def enable_console_output():
    """콘솔 출력 활성화"""
    import builtins
    original_print = builtins.print

    def console_print(*args, **kwargs):
        original_print(*args, **kwargs)

    builtins.print = console_print


def disable_console_output():
    """콘솔 출력 비활성화"""
    import builtins
    original_print = builtins.print

    def no_console_print(*args, **kwargs):
        pass  # 콘솔에 출력하지 않음

    builtins.print = no_console_print


# ==================== 진입점 ====================
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('-c', '--console', action='store_true', help='Enable console output')
    args = parser.parse_args()
    
    # 콘솔 출력 설정
    setup_console_output(args.console)
    
    app = QApplication(sys.argv)
    app.setApplicationName("NWN1 TransTool")
    app.setOrganizationName("YourName")
    
    # 🎨 윈도우 아이콘 설정
    if os.path.exists(ASSETS["icon"]):
        app.setWindowIcon(QIcon(ASSETS["icon"]))
    
    # 📄 UI 파일 로드
    if not os.path.exists(ASSETS["ui"]):
        print(f"❌ UI 파일 없음: {ASSETS['ui']}")
        sys.exit(1)
    
    FormClass, UiClass = uic.loadUiType(ASSETS["ui"])
    
    # 🪟 JsonTransTool 클래스를 사용 (이전 코드의 전체 클래스를 사용)
    from windows.main_window import JsonTransTool  # 위에서 정의된 클래스
    window = JsonTransTool(UiClass, FormClass)
    window.show()
    
    sys.exit(app.exec())


if __name__ == "__main__":
    if is_console_available():
        print("🚀 콘솔 모드가 활성화되었습니다. 로그를 확인하세요.")
    main()