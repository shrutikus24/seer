from app.schemas.static_analysis import (
    StaticAnalysisResponse,
)
from app.services.eslint_service import analyze_javascript_file
from app.services.ruff_service import analyze_python_file

PYTHON_EXTENSIONS = {".py"}

JAVASCRIPT_EXTENSIONS = {
    ".js",
    ".jsx",
    ".mjs",
    ".cjs",
    ".ts",
    ".tsx",
    ".mts",
    ".cts",
}


def analyze_file(
    filename: str,
    source_code: str,
) -> StaticAnalysisResponse:
    from pathlib import Path

    extension = Path(filename).suffix.lower()

    if extension in PYTHON_EXTENSIONS:
        return analyze_python_file(filename, source_code)

    if extension in JAVASCRIPT_EXTENSIONS:
        return analyze_javascript_file(filename, source_code)

    return StaticAnalysisResponse(
        analyzer="none",
        status="unsupported",
        findings=[],
        total_findings=0,
        error=f"Unsupported file extension: {extension or 'none'}",
    )


def analyze_files(
    files: list[dict[str, str]],
) -> list[StaticAnalysisResponse]:
    results = []

    for file in files:
        filename = file.get("filename", "")
        source_code = file.get("source_code", "")

        results.append(
            analyze_file(
                filename=filename,
                source_code=source_code,
            )
        )

    return results
