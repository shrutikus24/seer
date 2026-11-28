
from app.services.static_analysis_service import analyze_file


def test_python_file_uses_ruff():
    result = analyze_file(
        filename="sample.py",
        source_code="import os\n",
    )

    assert result.analyzer == "ruff"
    assert result.status == "completed"
    assert any(finding.rule == "F401" for finding in result.findings)


def test_javascript_file_uses_eslint():
    result = analyze_file(
        filename="sample.js",
        source_code="const unusedValue = 10;\n",
    )

    assert result.analyzer == "eslint"
    assert result.status == "completed"
    assert any(finding.rule == "no-unused-vars" for finding in result.findings)


def test_typescript_file_uses_eslint():
    result = analyze_file(
        filename="sample.ts",
        source_code='const unusedValue: string = "SEER";\n',
    )

    assert result.analyzer == "eslint"
    assert result.status == "completed"
    assert any(
        finding.rule == "@typescript-eslint/no-unused-vars"
        for finding in result.findings
    )


def test_unsupported_file_is_skipped():
    result = analyze_file(
        filename="sample.txt",
        source_code="Some text",
    )

    assert result.analyzer == "none"
    assert result.status == "unsupported"
    assert result.total_findings == 0
