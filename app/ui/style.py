def build_app_stylesheet() -> str:
    return """
QWidget {
  font-family: "Microsoft YaHei", "微软雅黑", "Segoe UI", sans-serif;
}
QMainWindow {
  background-color: #f3f6fb;
}
QStatusBar {
  background: #ffffff;
  border-top: 1px solid #dbe4f0;
  color: #3d4b63;
}
QPushButton {
  background: #175cd3;
  color: #ffffff;
  border: none;
  border-radius: 8px;
  padding: 8px 12px;
  font-weight: 600;
}
QPushButton:hover {
  background: #1e6ae8;
}
QPushButton:pressed {
  background: #1148a8;
}
QPushButton:disabled {
  background: #c8d2e2;
  color: #7f8ea7;
}
QLineEdit, QTextEdit, QComboBox, QListWidget {
  background: #ffffff;
  border: 1px solid #d4deea;
  border-radius: 8px;
  padding: 6px;
  selection-background-color: #d9e7ff;
}
QLabel {
  color: #1f2a3d;
}
QGroupBox {
  border: 1px solid #d7e1ef;
  border-radius: 10px;
  margin-top: 10px;
  background: #ffffff;
}
QGroupBox::title {
  subcontrol-origin: margin;
  left: 12px;
  padding: 0 4px;
  color: #344767;
  font-weight: 700;
}
"""
