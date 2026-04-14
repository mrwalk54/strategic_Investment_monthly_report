import shutil
import sys
import uuid
from pathlib import Path

from PySide6.QtCore import QThread, QUrl, Slot
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QFileDialog,
    QMessageBox,
    QApplication,
    QFrame,
    QHBoxLayout,
    QListWidgetItem,
    QMainWindow,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from app.services.business_profile_infer import INFER_MODE_ATTACHMENTS_ONLY, normalize_infer_mode
from app.services.company_context_service import CompanyContextService
from app.services.report_generation_service import ReportGenerationService
from app.services.runtime_checks import validate_generation_prerequisites
from app.storage.records_store import RecordsStore
from app.storage.settings_store import AppSettings, SettingsStore
from app.threads.business_profile_worker import BusinessProfileWorker
from app.threads.generation_worker import GenerationWorker
from app.threads.pdf_export_worker import PdfExportWorker
from app.ui.pages.generator_page import GeneratorPage
from app.ui.pages.records_page import RecordsPage
from app.ui.pages.settings_page import SettingsPage
from app.ui.style import build_app_stylesheet


class StrategicReportMainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("战投月报生成器")
        self.resize(1280, 860)
        self.project_root = Path(__file__).resolve().parents[1]
        self.data_dir = self.project_root / "data"
        self.output_dir = self.project_root / "output"
        self.settings_store = SettingsStore(self.data_dir / "settings.json")
        self.records_store = RecordsStore(self.data_dir / "records.json")
        self.settings = self.settings_store.load()
        self.generator_service = ReportGenerationService(self.output_dir, self.records_store)
        self.company_context_service = CompanyContextService()
        self.latest_html_path: Path | None = None
        self.latest_record_id: str | None = None
        self._generate_thread: QThread | None = None
        self._generate_worker: GenerationWorker | None = None
        self._infer_thread: QThread | None = None
        self._infer_worker: BusinessProfileWorker | None = None
        self._pdf_thread: QThread | None = None
        self._pdf_worker: PdfExportWorker | None = None

        root = QWidget(self)
        self.setCentralWidget(root)
        root_layout = QHBoxLayout(root)
        root_layout.setContentsMargins(12, 12, 12, 12)
        root_layout.setSpacing(12)

        nav_card = QFrame()
        nav_card.setStyleSheet("QFrame{background:#ffffff;border:1px solid #d6e0ef;border-radius:12px;}")
        nav_layout = QVBoxLayout(nav_card)
        nav_layout.setContentsMargins(12, 12, 12, 12)
        nav_layout.setSpacing(8)
        root_layout.addWidget(nav_card, 0)

        self.stack = QStackedWidget()
        root_layout.addWidget(self.stack, 1)

        self._nav_buttons: list[QPushButton] = []
        for idx, label in enumerate(["生成", "记录", "设置"]):
            button = QPushButton(label)
            button.setProperty("nav", True)
            button.setMinimumHeight(42)
            button.clicked.connect(lambda _=False, page_index=idx: self.switch_page(page_index))
            nav_layout.addWidget(button)
            self._nav_buttons.append(button)
        nav_layout.addStretch(1)

        self.generator_page = GeneratorPage()
        self.records_page = RecordsPage()
        self.settings_page = SettingsPage()

        self.stack.addWidget(self.generator_page)
        self.stack.addWidget(self.records_page)
        self.stack.addWidget(self.settings_page)
        self.switch_page(0)
        self._bind_signals()
        self._load_settings_to_ui()
        self.refresh_records_page()
        self.statusBar().showMessage("就绪")

    def switch_page(self, index: int) -> None:
        self.stack.setCurrentIndex(index)
        for i, btn in enumerate(self._nav_buttons):
            btn.setEnabled(i != index)

    def _bind_signals(self) -> None:
        self.generator_page.generate_requested.connect(self.on_generate_report)
        self.generator_page.open_html_requested.connect(self.on_open_latest_html)
        self.generator_page.export_pdf_requested.connect(self.on_export_latest_pdf)

        self.records_page.refresh_requested.connect(self.refresh_records_page)
        self.records_page.open_selected_html_requested.connect(self.on_open_selected_record_html)
        self.records_page.export_selected_pdf_requested.connect(self.on_export_selected_record_pdf)

        self.settings_page.save_requested.connect(self.on_save_settings)
        self.settings_page.add_company_requested.connect(self.on_add_company)
        self.settings_page.remove_company_requested.connect(self.on_remove_company)
        self.settings_page.infer_business_requested.connect(self.on_infer_business_profile)
        self.settings_page.business_profile_company_changed.connect(self.on_business_profile_company_changed)
        self.settings_page.business_profile_text_changed.connect(self.on_business_profile_text_changed)
        self.settings_page.add_attachment_requested.connect(self.on_add_attachment)
        self.settings_page.remove_attachment_requested.connect(self.on_remove_attachment)

    def _load_settings_to_ui(self) -> None:
        self.settings_page.api_key_edit.setText(self.settings.api_key)
        self.settings_page.base_url_edit.setText(self.settings.base_url)
        self.settings_page.model_edit.setText(self.settings.model)

        self.settings_page.company_list.clear()
        self.settings_page.company_list.addItems(self.settings.company_names)
        self.generator_page.set_companies(self.settings.company_names)
        self.settings_page.set_business_profile_companies(self.settings.company_names)
        self.settings_page.set_infer_mode(normalize_infer_mode(self.settings.business_profile_infer_mode))
        self.on_business_profile_company_changed(self.settings_page.selected_business_company())

    def on_save_settings(self) -> None:
        selected_company = self.settings_page.selected_business_company()
        selected_text = self.settings_page.business_profile_edit.toPlainText().strip()
        business_profiles = dict(self.settings.business_profiles)
        if selected_company:
            business_profiles[selected_company] = selected_text
        valid_company_names = [self.settings_page.company_list.item(i).text() for i in range(self.settings_page.company_list.count())]
        business_profiles = {k: v for k, v in business_profiles.items() if k in valid_company_names}
        business_attachments = {
            k: list(v) for k, v in self.settings.business_profile_attachments.items() if k in valid_company_names
        }
        self.settings = AppSettings(
            api_key=self.settings_page.api_key_edit.text().strip(),
            base_url=self.settings_page.base_url_edit.text().strip() or "https://api.openai.com/v1",
            model=self.settings_page.model_edit.text().strip() or "gpt-4o-mini",
            company_names=valid_company_names,
            business_profiles=business_profiles,
            business_profile_attachments=business_attachments,
            business_profile_infer_mode=normalize_infer_mode(self.settings_page.get_infer_mode()),
        )
        self.settings_store.save(self.settings)
        self.generator_page.set_companies(self.settings.company_names)
        self.settings_page.set_business_profile_companies(self.settings.company_names)
        self.on_business_profile_company_changed(self.settings_page.selected_business_company())
        self.statusBar().showMessage("设置已保存", 3000)

    def on_add_company(self, company_name: str) -> None:
        if not company_name:
            return
        existing = [self.settings_page.company_list.item(i).text() for i in range(self.settings_page.company_list.count())]
        if company_name in existing:
            return
        self.settings_page.company_list.addItem(company_name)
        self.settings_page.company_input.clear()
        self.settings_page.set_business_profile_companies(existing + [company_name])
        self.settings_page.company_list.setCurrentRow(self.settings_page.company_list.count() - 1)
        if company_name not in self.settings.business_profiles:
            self.settings.business_profiles[company_name] = ""
        self.settings.business_profile_attachments.setdefault(company_name, [])

    def on_remove_company(self) -> None:
        row = self.settings_page.company_list.currentRow()
        if row >= 0:
            removed_item = self.settings_page.company_list.takeItem(row)
            if removed_item is not None:
                name = removed_item.text()
                self.settings.business_profiles.pop(name, None)
                self.settings.business_profile_attachments.pop(name, None)
                slug = self._safe_company_slug(name)
                folder = self.data_dir / "attachments" / slug
                if folder.is_dir():
                    shutil.rmtree(folder, ignore_errors=True)
            companies = [self.settings_page.company_list.item(i).text() for i in range(self.settings_page.company_list.count())]
            self.settings_page.set_business_profile_companies(companies)
            if self.settings_page.company_list.count() > 0:
                self.settings_page.company_list.setCurrentRow(0)
                self.on_business_profile_company_changed(self.settings_page.company_list.item(0).text())
            else:
                self.settings_page.set_business_profile_text("")
                self.settings_page.set_attachment_paths([])

    def on_business_profile_company_changed(self, company_name: str) -> None:
        self.settings_page.set_business_profile_text(self.settings.business_profiles.get(company_name, ""))
        self.settings_page.set_attachment_paths(self.settings.business_profile_attachments.get(company_name, []))

    def on_business_profile_text_changed(self, text: str) -> None:
        company_name = self.settings_page.selected_business_company()
        if company_name:
            self.settings.business_profiles[company_name] = text

    def on_infer_business_profile(self, company_name: str) -> None:
        if self._infer_thread and self._infer_thread.isRunning():
            QMessageBox.information(self, "提示", "当前已有近期业务推测任务在执行，请稍候。")
            return
        if not company_name:
            QMessageBox.information(self, "提示", "请先选择公司。")
            return
        if not self.settings.api_key.strip():
            QMessageBox.warning(self, "提示", "请先配置 API Key，再执行近期业务推测。")
            return

        infer_mode = normalize_infer_mode(self.settings_page.get_infer_mode())
        attachment_paths = self._resolved_attachment_paths(company_name)
        if infer_mode == INFER_MODE_ATTACHMENTS_ONLY and not attachment_paths:
            QMessageBox.warning(self, "提示", "当前为「仅上传附件」模式，请先添加 PDF / DOCX / TXT 附件。")
            return

        self.settings_page.infer_business_btn.setEnabled(False)
        self.statusBar().showMessage(f"正在推测 {company_name} 近期业务...")
        self._infer_thread = QThread(self)
        self._infer_worker = BusinessProfileWorker(
            service=self.company_context_service,
            company_name=company_name,
            user_requirement=self.generator_page.requirement_edit.toPlainText().strip(),
            settings=self.settings,
            infer_mode=infer_mode,
            attachment_paths=attachment_paths,
        )
        self._infer_worker.moveToThread(self._infer_thread)
        self._infer_thread.started.connect(self._infer_worker.run)
        self._infer_worker.succeeded.connect(self._on_infer_business_success)
        self._infer_worker.failed.connect(self._on_infer_business_failed)
        self._infer_worker.finished.connect(self._on_infer_business_finished)
        self._infer_worker.finished.connect(self._infer_thread.quit)
        self._infer_thread.finished.connect(self._infer_thread.deleteLater)
        self._infer_thread.start()

    def _on_infer_business_success(self, company_name: str, summary: str, sources: list) -> None:
        self.settings.business_profiles[company_name] = summary
        if self.settings_page.selected_business_company() == company_name:
            self.settings_page.set_business_profile_text(summary)
        self.statusBar().showMessage(f"近期业务推测完成：{company_name}（来源 {len(sources)} 条）", 5000)

    def _on_infer_business_failed(self, message: str) -> None:
        QMessageBox.critical(self, "推测失败", message)
        self.statusBar().showMessage("近期业务推测失败", 5000)

    def _on_infer_business_finished(self) -> None:
        self.settings_page.infer_business_btn.setEnabled(True)
        if self._infer_worker is not None:
            self._infer_worker.deleteLater()
        self._infer_worker = None
        self._infer_thread = None

    def on_generate_report(self, company_name: str, user_requirement: str) -> None:
        if self._generate_thread and self._generate_thread.isRunning():
            QMessageBox.information(self, "提示", "当前已有生成任务在执行，请稍候。")
            return
        if self._pdf_thread and self._pdf_thread.isRunning():
            QMessageBox.information(self, "提示", "当前正在导出 PDF，请稍候再生成。")
            return
        error = validate_generation_prerequisites(company_name, self.settings)
        if error:
            QMessageBox.warning(self, "提示", error)
            if "API Key" in error:
                self.switch_page(2)
            return

        self.generator_page.set_generating(True)
        self.generator_page.append_log(f"开始生成：{company_name}")
        self.statusBar().showMessage("正在后台生成月报...")

        self._generate_thread = QThread(self)
        self._generate_worker = GenerationWorker(
            service=self.generator_service,
            company_name=company_name,
            user_requirement=user_requirement,
            settings=self.settings,
        )
        self._generate_worker.moveToThread(self._generate_thread)
        self._generate_thread.started.connect(self._generate_worker.run)
        self._generate_worker.progress.connect(self._on_generate_progress)
        self._generate_worker.succeeded.connect(self._on_generate_success)
        self._generate_worker.failed.connect(self._on_generate_failed)
        self._generate_worker.finished.connect(self._on_generate_finished)
        self._generate_worker.finished.connect(self._generate_thread.quit)
        self._generate_thread.finished.connect(self._generate_thread.deleteLater)
        self._generate_thread.start()

    @Slot(str)
    def _on_generate_progress(self, message: str) -> None:
        self.generator_page.append_log(message)

    def _on_generate_success(self, result: dict) -> None:
        self.latest_html_path = self._resolve_report_path(result["html_path"])
        self.latest_record_id = result["record_id"]
        self.generator_page.append_log(f"生成完成：{self.latest_html_path}")
        self.refresh_records_page()
        self.statusBar().showMessage("月报生成成功", 5000)

    def _on_generate_failed(self, message: str) -> None:
        QMessageBox.critical(self, "生成失败", message)
        self.statusBar().showMessage("月报生成失败", 5000)

    def _on_generate_finished(self) -> None:
        self.generator_page.set_generating(False)
        if self._generate_worker is not None:
            self._generate_worker.deleteLater()
        self._generate_worker = None
        self._generate_thread = None

    def on_open_latest_html(self) -> None:
        if not self.latest_html_path or not self.latest_html_path.exists():
            QMessageBox.information(self, "提示", "当前没有可打开的HTML报告。")
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.latest_html_path)))

    def on_export_latest_pdf(self) -> None:
        if not self.latest_html_path:
            QMessageBox.information(self, "提示", "请先生成HTML报告。")
            return
        if not self.latest_html_path.exists():
            QMessageBox.warning(self, "提示", "HTML 文件不存在，请重新生成。")
            return
        self._start_pdf_export(
            self.latest_html_path,
            self.latest_record_id,
            log_line="开始导出 PDF...",
        )

    def refresh_records_page(self) -> None:
        records = self.records_store.list_all()
        self.records_page.records_list.clear()
        for record in records:
            item = QListWidgetItem(f"{record.created_at} | {record.company_name} | {record.status}")
            item.setData(256, record.record_id)
            self.records_page.records_list.addItem(item)

    def _get_selected_record(self):
        selected = self.records_page.records_list.currentItem()
        if selected is None:
            return None
        record_id = selected.data(256)
        for record in self.records_store.list_all():
            if record.record_id == record_id:
                self.records_page.detail.setPlainText(
                    f"公司：{record.company_name}\n时间：{record.created_at}\n需求：{record.requirement}\nHTML：{record.html_path}\nPDF：{record.pdf_path or '未导出'}"
                )
                return record
        return None

    def on_open_selected_record_html(self) -> None:
        record = self._get_selected_record()
        if record is None:
            return
        html_path = self._resolve_report_path(record.html_path)
        if html_path.exists():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(html_path)))

    def on_export_selected_record_pdf(self) -> None:
        record = self._get_selected_record()
        if record is None:
            return
        html_path = self._resolve_report_path(record.html_path)
        if not html_path.exists():
            QMessageBox.warning(self, "提示", "HTML 文件不存在。")
            return
        self._start_pdf_export(html_path, record.record_id)

    def _set_pdf_export_busy_ui(self, busy: bool) -> None:
        self.generator_page.set_pdf_export_busy(busy)
        self.records_page.set_pdf_export_busy(busy)

    def _start_pdf_export(self, html_path: Path, record_id: str | None, *, log_line: str | None = None) -> None:
        if self._pdf_thread and self._pdf_thread.isRunning():
            QMessageBox.information(self, "提示", "当前已有 PDF 导出任务在执行，请稍候。")
            return
        if log_line:
            self.generator_page.append_log(log_line)
        self._set_pdf_export_busy_ui(True)
        self.statusBar().showMessage("正在后台导出 PDF...")

        self._pdf_thread = QThread(self)
        self._pdf_worker = PdfExportWorker(self.generator_service, html_path, record_id)
        self._pdf_worker.moveToThread(self._pdf_thread)
        self._pdf_thread.started.connect(self._pdf_worker.run)
        self._pdf_worker.succeeded.connect(self._on_pdf_export_success)
        self._pdf_worker.failed.connect(self._on_pdf_export_failed)
        self._pdf_worker.finished.connect(self._on_pdf_export_finished)
        self._pdf_worker.finished.connect(self._pdf_thread.quit)
        self._pdf_thread.finished.connect(self._pdf_thread.deleteLater)
        self._pdf_thread.start()

    @Slot(str)
    def _on_pdf_export_success(self, pdf_path_str: str) -> None:
        self.generator_page.append_log(f"PDF导出完成：{pdf_path_str}")
        self.statusBar().showMessage(f"已导出 PDF：{pdf_path_str}", 5000)
        self.refresh_records_page()

    @Slot(str)
    def _on_pdf_export_failed(self, message: str) -> None:
        QMessageBox.critical(self, "导出失败", message)
        self.statusBar().showMessage("PDF 导出失败", 5000)

    def _on_pdf_export_finished(self) -> None:
        self._set_pdf_export_busy_ui(False)
        if self._pdf_worker is not None:
            self._pdf_worker.deleteLater()
        self._pdf_worker = None
        self._pdf_thread = None

    def _resolve_report_path(self, raw_path: str | Path) -> Path:
        path = Path(raw_path)
        if path.is_absolute():
            return path
        return (self.project_root / path).resolve()

    @staticmethod
    def _safe_company_slug(company_name: str) -> str:
        cleaned = "".join(ch if ch.isalnum() or ch in "._-" else "_" for ch in company_name.strip())
        cleaned = cleaned.strip("_") or "company"
        return cleaned[:80]

    def _resolve_attachment_path(self, stored: str) -> Path:
        p = Path(stored)
        if p.is_absolute():
            return p.resolve()
        return (self.project_root / p).resolve()

    def _resolved_attachment_paths(self, company_name: str) -> list[str]:
        rels = self.settings.business_profile_attachments.get(company_name, [])
        out: list[str] = []
        for r in rels:
            path = self._resolve_attachment_path(str(r))
            if path.is_file():
                out.append(str(path))
        return out

    def on_add_attachment(self, company_name: str) -> None:
        if not company_name:
            return
        paths, _ = QFileDialog.getOpenFileNames(
            self,
            "选择附件",
            "",
            "PDF / Word / 文本 (*.pdf *.docx *.doc *.txt);;所有文件 (*.*)",
        )
        if not paths:
            return
        dest_dir = self.data_dir / "attachments" / self._safe_company_slug(company_name)
        dest_dir.mkdir(parents=True, exist_ok=True)
        bucket = self.settings.business_profile_attachments.setdefault(company_name, [])
        for src in paths:
            src_path = Path(src)
            dest_name = f"{uuid.uuid4().hex[:8]}_{src_path.name}"
            dest_path = dest_dir / dest_name
            shutil.copy2(src_path, dest_path)
            rel = str(dest_path.relative_to(self.project_root))
            if rel not in bucket:
                bucket.append(rel)
        if self.settings_page.selected_business_company() == company_name:
            self.settings_page.set_attachment_paths(bucket)

    def on_remove_attachment(self, company_name: str, stored_path: str) -> None:
        bucket = self.settings.business_profile_attachments.get(company_name, [])
        if stored_path in bucket:
            bucket.remove(stored_path)
        resolved = self._resolve_attachment_path(stored_path)
        attachments_root = (self.data_dir / "attachments").resolve()
        try:
            if resolved.exists() and attachments_root in resolved.parents:
                resolved.unlink(missing_ok=True)
        except OSError:
            pass
        if self.settings_page.selected_business_company() == company_name:
            self.settings_page.set_attachment_paths(list(bucket))


def main() -> int:
    app = QApplication.instance() or QApplication(sys.argv)
    app.setStyleSheet(build_app_stylesheet())
    window = StrategicReportMainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
