
from app.services.ruff_service import analyze_python_file


def test_detects_unused_import():
    source_code = """
import os

def greet():
    return "Hello SEER"
"""

    result = analyze_python_file(
        filename="sample.py",
        source_code=source_code,
    )

    assert result.status == "completed"
    assert result.total_findings >= 1
    assert any(finding.rule == "F401" for finding in result.findings)


def test_clean_python_file():
    source_code = """
def greet(name: str) -> str:
    return f"Hello {name}"
"""

    result = analyze_python_file(
        filename="clean.py",
        source_code=source_code,
    )

    assert result.status == "completed"
    assert result.total_findings == 0


def test_rejects_large_file():
    source_code = "x = 1\n" * 100_000

    result = analyze_python_file(
        filename="large.py",
        source_code=source_code,
    )

    assert result.status == "failed"
    assert result.total_findings == 0
    assert "500 KB" in result.error
