from pathlib import Path

from app.storage.records_store import ReportRecord, RecordsStore


def test_records_store_append_and_list(tmp_path: Path):
    store = RecordsStore(tmp_path / "records.json")
    record = ReportRecord(
        record_id="r1",
        created_at="2026-04-13T12:00:00",
        company_name="川发展",
        requirement="关注低空经济",
        html_path="out/report.html",
        pdf_path="out/report.pdf",
        status="success",
    )
    store.append(record)
    listed = store.list_all()

    assert len(listed) == 1
    assert listed[0].record_id == "r1"
    assert listed[0].company_name == "川发展"
