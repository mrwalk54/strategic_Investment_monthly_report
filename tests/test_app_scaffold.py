import pytest

qt_widgets = pytest.importorskip("PySide6.QtWidgets")
QApplication = qt_widgets.QApplication
QPushButton = qt_widgets.QPushButton

from app.main import StrategicReportMainWindow


def test_main_window_has_three_navigation_pages():
    app = QApplication.instance() or QApplication([])
    window = StrategicReportMainWindow()

    assert window.stack.count() == 3

    labels = [btn.text() for btn in window.findChildren(QPushButton) if btn.property("nav") is True]
    assert labels == ["生成", "记录", "设置"]

    window.close()
    app.quit()
