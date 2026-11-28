
from app.services.eslint_service import analyze_javascript_file


def test_detects_unused_javascript_variable():
    source_code = """
const unusedVariable = 10;

function greet() {
    console.log("Hello SEER");
}

greet();
"""

    result = analyze_javascript_file(
        filename="sample.js",
        source_code=source_code,
    )

    assert result.status == "completed"
    assert result.total_findings >= 1
    assert any(
        finding.rule == "no-unused-vars"
        for finding in result.findings
    )


def test_detects_unused_typescript_variable():
    source_code = """
function greet(name: string): string {
    return "Hello SEER";
}

const unusedMessage: string = "Unused";
"""

    result = analyze_javascript_file(
        filename="sample.ts",
        source_code=source_code,
    )

    assert result.status == "completed"
    assert any(
        finding.rule == "@typescript-eslint/no-unused-vars"
        for finding in result.findings
    )


def test_rejects_unsupported_extension():
    result = analyze_javascript_file(
        filename="sample.py",
        source_code="print('hello')",
    )

    assert result.status == "failed"
    assert result.total_findings == 0
    assert "Unsupported file extension" in result.error


def test_rejects_large_file():
    source_code = "const value = 1;\n" * 100_000

    result = analyze_javascript_file(
        filename="large.js",
        source_code=source_code,
    )

    assert result.status == "failed"
    assert result.total_findings == 0
    assert "500 KB" in result.error
