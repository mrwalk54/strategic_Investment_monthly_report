import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
qt_widgets = pytest.importorskip("PySide6.QtWidgets")
QApplication = qt_widgets.QApplication

from app.ui.pages.settings_page import SettingsPage


def test_settings_page_has_business_profile_controls():
    app = QApplication.instance() or QApplication([])
    page = SettingsPage()

    assert page.infer_company_combo is not None
    assert page.infer_business_btn is not None
    assert page.business_profile_edit is not None

    page.close()
    app.quit()


def test_settings_page_infer_signal_emits_selected_company():
    app = QApplication.instance() or QApplication([])
    page = SettingsPage()
    page.set_business_profile_companies(["川发展", "四川国投"])
    page.infer_company_combo.setCurrentText("四川国投")

    captured: list[str] = []
    page.infer_business_requested.connect(captured.append)
    page.infer_business_btn.click()

    assert captured == ["四川国投"]

    page.close()
    app.quit()


def test_settings_page_upper_company_selection_syncs_business_profile_company():
    app = QApplication.instance() or QApplication([])
    page = SettingsPage()
    page.company_list.addItems(["川发展", "四川国投"])
    page.set_business_profile_companies(["川发展", "四川国投"])

    captured: list[str] = []
    page.business_profile_company_changed.connect(captured.append)
    page.company_list.setCurrentRow(1)

    assert page.selected_business_company() == "四川国投"
    assert captured[-1] == "四川国投"

    page.close()
    app.quit()
