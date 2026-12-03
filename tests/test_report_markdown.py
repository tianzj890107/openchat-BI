"""Markdown reports are accepted like PDF/Word uploads."""
from pathlib import Path

from bi_agent.report.parser import parse_report
from bi_agent.report.store import ReportStore


def test_markdown_parser_keeps_text_and_tables(tmp_path):
    path = tmp_path / "经营分析.md"
    path.write_text("# 经营分析\n\n| 客户 | 金额 |\n| --- | --- |\n| A | 12 |\n\n结论：覆盖不足。", encoding="utf-8")
    result = parse_report(str(path))
    assert result.ext == ".md"
    assert result.page_count == 1
    assert "经营分析" in result.text
    assert "覆盖不足" in result.text
    assert result.text_length > 0


def test_report_store_accepts_markdown_and_lists_it(tmp_path):
    store = ReportStore(str(tmp_path))
    record = store.save(filename="经营分析.md", data="# 经营分析\n\n结论：覆盖不足。".encode())
    assert record.ext == ".md"
    assert record.filename == "经营分析.md"
    listed = store.list()
    assert any(item.id == record.id for item in listed)
