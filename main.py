import sys
import os
from PyQt6.QtWidgets import QApplication
from PyQt6 import uic
from PyQt6.QtGui import QIcon
from windows.main_window import JsonTransTool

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


# ==================== 진입점 ====================
def main():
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
    
    # 🪟 메인 윈도우 생성
    window = JsonTransTool(UiClass, FormClass)
    window.show()
    
    sys.exit(app.exec())


if __name__ == "__main__":
    main()