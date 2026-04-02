# core/models.py
from PyQt6.QtCore import QAbstractTableModel, Qt
from PyQt6.QtWidgets import QCheckBox, QWidget, QHBoxLayout
from PyQt6.QtCore import pyqtSignal

class DataTableModel(QAbstractTableModel):
    def __init__(self, data_list):
        super().__init__()
        self._data = data_list
        self.headers = ["선택", "File", "KeyPath", "Original", "Translated"]
        self.checked_states = [True] * len(self._data)  # 선택 상태를 관리

    def rowCount(self, parent=None):
        return len(self._data)

    def columnCount(self, parent=None):
        return len(self.headers)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None

        row = index.row()
        col = index.column()

        if role == Qt.ItemDataRole.CheckStateRole and col == 0:
            return Qt.CheckState.Checked if self.checked_states[row] else Qt.CheckState.Unchecked

        if role == Qt.ItemDataRole.DisplayRole or role == Qt.ItemDataRole.EditRole:
            if col == 0:  # 🔥 선택 열에 행 번호 표시 (옵션)
                return str(row + 1)  # 행 번호 (1부터 시작)
            elif col == 1:
                return self._data[row]['File']
            elif col == 2:
                return self._data[row]['KeyPath']
            elif col == 3:
                return self._data[row]['Original']
            elif col == 4:
                return self._data[row]['Translated']

        return None

    def setData(self, index, value, role=Qt.ItemDataRole.EditRole):
        if not index.isValid():
            return False

        row = index.row()
        col = index.column()

        if role == Qt.ItemDataRole.CheckStateRole and col == 0:
            self.checked_states[row] = value
            self.dataChanged.emit(index, index, [role])
            return True

        if role == Qt.ItemDataRole.EditRole and col == 4:  # Translated 열만 편집 가능
            self._data[row]['Translated'] = value
            self.dataChanged.emit(index, index, [role])
            return True

        return False

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if role == Qt.ItemDataRole.DisplayRole and orientation == Qt.Orientation.Horizontal:
            return self.headers[section]
        return None

    def flags(self, index):
        if index.column() == 0:
            return Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsUserCheckable
        elif index.column() == 3:  # Original 열 (편집 불가능)
            return Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
        elif index.column() == 4:  # Translated 열 (편집 가능)
            return Qt.ItemFlag.ItemIsEditable | Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
        else:
            return Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable

    def toggle_all_checkboxes(self, checked):
        self.checked_states = [checked] * len(self._data)
        self.dataChanged.emit(
            self.index(0, 0),
            self.index(self.rowCount() - 1, 0),
            [Qt.ItemDataRole.CheckStateRole]
        )