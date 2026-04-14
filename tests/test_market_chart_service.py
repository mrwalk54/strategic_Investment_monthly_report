from pathlib import Path

from app.services.market_chart_service import MarketChartService


def test_market_chart_service_generates_eight_charts(tmp_path: Path):
    service = MarketChartService(output_root=tmp_path)
    charts = service.generate()

    assert len(charts) == 8
    for item in charts:
        assert Path(item["path"]).exists()
