import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
qt_widgets = pytest.importorskip("PySide6.QtWidgets")
QApplication = qt_widgets.QApplication

from app.ui.pages.generator_page import GeneratorPage
from app.ui.pages.records_page import RecordsPage


def test_generator_page_set_generating_toggles_button_and_status():
    app = QApplication.instance() or QApplication([])
    page = GeneratorPage()

    page.set_generating(True)
    assert not page.generate_btn.isEnabled()
    assert not page.export_pdf_btn.isEnabled()
    assert "正在生成" in page.status_label.text()

    page.set_generating(False)
    assert page.generate_btn.isEnabled()
    assert page.export_pdf_btn.isEnabled()

    page.close()
    app.quit()


def test_generator_page_pdf_export_busy_disables_generate_and_export():
    app = QApplication.instance() or QApplication([])
    page = GeneratorPage()

    page.set_pdf_export_busy(True)
    assert not page.generate_btn.isEnabled()
    assert not page.export_pdf_btn.isEnabled()

    page.set_pdf_export_busy(False)
    assert page.generate_btn.isEnabled()
    assert page.export_pdf_btn.isEnabled()

    page.close()
    app.quit()


def test_generator_page_generating_still_disables_export_after_pdf_busy_cleared():
    app = QApplication.instance() or QApplication([])
    page = GeneratorPage()

    page.set_generating(True)
    page.set_pdf_export_busy(True)
    page.set_pdf_export_busy(False)
    assert not page.export_pdf_btn.isEnabled()

    page.set_generating(False)
    assert page.export_pdf_btn.isEnabled()

    page.close()
    app.quit()


def test_records_page_pdf_export_busy_toggles_export_only():
    app = QApplication.instance() or QApplication([])
    page = RecordsPage()

    assert page.export_pdf_btn.isEnabled()
    page.set_pdf_export_busy(True)
    assert not page.export_pdf_btn.isEnabled()
    page.set_pdf_export_busy(False)
    assert page.export_pdf_btn.isEnabled()

    page.close()
    app.quit()
