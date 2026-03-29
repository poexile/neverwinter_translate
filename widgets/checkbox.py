"""체크박스 위젯"""

from PyQt6.QtWidgets import QWidget, QCheckBox, QHBoxLayout
from PyQt6.QtCore import Qt

class CheckBoxWidget(QWidget):
    """테이블용 체크박스 위젯"""
    
    def __init__(self, parent=None, checked: bool = True):
        super().__init__(parent)
        self.checkbox = QCheckBox()
        self.checkbox.setChecked(checked)
        self.checkbox.setStyleSheet("margin: 0px; padding: 0px;")
        
        layout = QHBoxLayout(self)
        layout.addWidget(self.checkbox)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setContentsMargins(0, 0, 0, 0)
        self.setLayout(layout)
    
    def get_checkbox(self) -> QCheckBox:
        return self.checkbox