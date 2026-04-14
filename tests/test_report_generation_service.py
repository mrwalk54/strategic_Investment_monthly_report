from pathlib import Path

from app.services.report_generation_service import ReportGenerationService
from app.storage.records_store import RecordsStore
from app.storage.settings_store import AppSettings


def test_report_generation_uses_saved_business_profile(tmp_path: Path):
    records_store = RecordsStore(tmp_path / "records.json")
    service = ReportGenerationService(tmp_path, records_store)
    service.company_context_service._ddgs_search = lambda _q, _m: []
    service.news_service.set_llm_config = lambda *args, **kwargs: None
    service.news_service.generate = lambda **kwargs: {"国内宏观": [], "农业经营": [], "资管市场": [], "安全应急": [], "省企动态": []}
    service.news_service.last_run_stats = {
        "国内宏观": {"query_count": 0, "raw_count": 0, "deduped_count": 0, "fallback_count": 0}
    }
    service.chart_service.generate = lambda: []

    captured_report_data = {}

    def fake_build(report_data: dict) -> Path:
        captured_report_data.update(report_data)
        html_path = tmp_path / "report.html"
        html_path.write_text("<html></html>", encoding="utf-8")
        return html_path

    service.builder.build = fake_build

    settings = AppSettings(
        api_key="k",
        business_profiles={"四川发展": "已保存推测：公司聚焦产业投资、基金管理与区域协同。"},
    )
    service.generate("四川发展", "关注低空经济", settings)

    assert captured_report_data["company_context"]["business_summary"] == "已保存推测：公司聚焦产业投资、基金管理与区域协同。"
