from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Callable
from uuid import uuid4

from app.services.company_context_service import CompanyContextService
from app.services.market_chart_service import MarketChartService
from app.services.news_pipeline_service import NewsPipelineService
from app.services.pdf_export_service import PdfExportService
from app.services.report_builder_service import ReportBuilderService
from app.storage.records_store import RecordsStore, ReportRecord
from app.storage.settings_store import AppSettings


class ReportGenerationService:
    def __init__(self, output_root: Path, records_store: RecordsStore) -> None:
        self.output_root = Path(output_root)
        self.records_store = records_store
        self.company_context_service = CompanyContextService()
        self.news_service = NewsPipelineService()
        self.chart_service = MarketChartService(self.output_root)
        self.builder = ReportBuilderService(self.output_root)
        self.pdf_export = PdfExportService()

    def generate(
        self,
        company_name: str,
        user_requirement: str,
        settings: AppSettings,
        progress_callback: Callable[[str], None] | None = None,
    ) -> dict:
        def emit(message: str) -> None:
            if progress_callback is not None:
                progress_callback(message)

        steps: list[str] = []
        steps.append("步骤1/4：正在生成公司业务上下文...")
        emit(steps[-1])
        company_context = self.company_context_service.build_context(company_name, user_requirement, settings)
        steps.append(f"步骤1完成：公司信息来源 {len(company_context.get('sources', []))} 条。")
        emit(steps[-1])

        steps.append("步骤2/4：正在按板块执行 DDGS 搜索与大模型重排序...")
        emit(steps[-1])
        self.news_service.set_llm_config(
            api_key=settings.api_key,
            base_url=settings.base_url,
            model=settings.model,
        )
        sections = self.news_service.generate(
            company_name=company_name,
            user_requirement=user_requirement,
            business_summary=company_context.get("business_summary", ""),
        )
        for section, stat in self.news_service.last_run_stats.items():
            steps.append(
                f"  - {section}: 查询{stat['query_count']}次, 抓取{stat['raw_count']}条, 去重后{stat['deduped_count']}条, "
                f"重排{stat.get('rerank', 'n/a')}, 兜底{stat['fallback_count']}条"
            )
            emit(steps[-1])
        steps.append("步骤2完成：已完成 LLM 总结与业务关联融合。")
        emit(steps[-1])

        steps.append("步骤3/4：正在生成市场监控图表...")
        emit(steps[-1])
        market_charts = self.chart_service.generate()
        for chart in market_charts:
            chart["path"] = Path(chart["path"]).resolve().as_uri()
        steps.append(f"步骤3完成：生成图表 {len(market_charts)} 张。")
        emit(steps[-1])

        steps.append("步骤4/4：正在渲染 HTML 报告...")
        emit(steps[-1])
        report_data = {
            "company_context": company_context,
            "sections": sections,
            "market_charts": market_charts,
        }
        html_path = self.builder.build(report_data)
        steps.append("步骤4完成：HTML 生成成功。")
        emit(steps[-1])

        record = ReportRecord(
            record_id=uuid4().hex,
            created_at=datetime.now().isoformat(timespec="seconds"),
            company_name=company_name,
            requirement=user_requirement.strip(),
            html_path=str(html_path),
            pdf_path="",
            status="success",
        )
        self.records_store.append(record)
        return {"html_path": html_path, "record_id": record.record_id, "steps": steps}

    def export_pdf(self, html_path: Path, record_id: str | None = None) -> Path:
        pdf_path = self.pdf_export.export(html_path)
        if record_id:
            self.records_store.update_pdf_path(record_id, str(pdf_path))
        return pdf_path
