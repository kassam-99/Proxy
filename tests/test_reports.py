"""Tests for the multi-format report writers."""

import json
import os

import pytest

from ReportGenerator import Report_Generator

SAMPLE = [{"Name": "John", "Age": 30}, {"Name": "Jane", "Age": 25}]


@pytest.fixture()
def gen():
    return Report_Generator()


def test_csv_report(gen, tmp_path):
    gen.CSV_GenerateReport(SAMPLE, filename="r.csv", output_dir=str(tmp_path), interactive=False)
    out = tmp_path / "r.csv"
    assert out.exists()
    text = out.read_text(encoding="utf-8")
    assert "Name" in text and "John" in text


def test_json_report(gen, tmp_path):
    gen.JSON_GenerateReport(SAMPLE, filename="r.json", output_dir=str(tmp_path), interactive=False)
    out = tmp_path / "r.json"
    assert out.exists()
    data = json.loads(out.read_text(encoding="utf-8"))
    assert "metadata" in data
    assert data["data"] == SAMPLE


def test_txt_report(gen, tmp_path):
    gen.TXT_GenerateReport(SAMPLE, filename="r.txt", output_dir=str(tmp_path), interactive=False)
    assert (tmp_path / "r.txt").exists()


def test_xml_report(gen, tmp_path):
    gen.XML_GenerateReport(SAMPLE, filename="r.xml", output_dir=str(tmp_path), interactive=False)
    out = tmp_path / "r.xml"
    assert out.exists()
    assert "<report>" in out.read_text(encoding="utf-8")


def test_html_report(gen, tmp_path):
    gen.HTML_GenerateReport(SAMPLE, filename="r.html", output_dir=str(tmp_path), interactive=False)
    out = tmp_path / "r.html"
    assert out.exists()
    assert "<table>" in out.read_text(encoding="utf-8")


def test_md_report(gen, tmp_path):
    gen.MD_GenerateReport(SAMPLE, filename="r.md", output_dir=str(tmp_path), interactive=False)
    out = tmp_path / "r.md"
    assert out.exists()
    assert "| Age | Name |" in out.read_text(encoding="utf-8")


def test_empty_data_skips_file(gen, tmp_path):
    gen.CSV_GenerateReport([], filename="empty.csv", output_dir=str(tmp_path), interactive=False)
    assert not (tmp_path / "empty.csv").exists()


def test_pdf_report_optional(gen, tmp_path):
    """PDF works when reportlab is installed and is skipped gracefully otherwise."""
    gen.PDF_GenerateReport(SAMPLE, filename="r.pdf", output_dir=str(tmp_path), interactive=False)
    out = tmp_path / "r.pdf"
    try:
        import reportlab  # noqa: F401
        assert out.exists()
    except ImportError:
        assert not out.exists()
