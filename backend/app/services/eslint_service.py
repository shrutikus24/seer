import json
import subprocess
import tempfile
from pathlib import Path

from app.schemas.static_analysis import (
    StaticAnalysisFinding,
    StaticAnalysisResponse,
)

ESLINT_TIMEOUT_SECONDS = 15
MAX_SOURCE_SIZE = 500_000
ESLINT_RUNNER = Path(__file__).resolve().parents[3] / "eslint_runner"
ESLINT_EXECUTABLE = ESLINT_RUNNER / "node_modules" / "eslint" / "bin" / "eslint.js"


SUPPORTED_EXTENSIONS = {
    ".js",
    ".jsx",
    ".mjs",
    ".cjs",
    ".ts",
    ".tsx",
    ".mts",
    ".cts",
}


def analyze_javascript_file(
    filename: str,
    source_code: str,
) -> StaticAnalysisResponse:
    extension = Path(filename).suffix.lower()

    if extension not in SUPPORTED_EXTENSIONS:
        return StaticAnalysisResponse(
            analyzer="eslint",
            status="failed",
            findings=[],
            total_findings=0,
            error=f"Unsupported file extension: {extension or 'none'}",
        )

    if len(source_code.encode("utf-8")) > MAX_SOURCE_SIZE:
        return StaticAnalysisResponse(
            analyzer="eslint",
            status="failed",
            findings=[],
            total_findings=0,
            error="Source file exceeds the 500 KB analysis limit.",
        )

    if not ESLINT_EXECUTABLE.is_file():
        return StaticAnalysisResponse(
            analyzer="eslint",
            status="failed",
            findings=[],
            total_findings=0,
            error="ESLint installation not found. Check eslint_runner.",
        )

    try:
        with tempfile.TemporaryDirectory(
            prefix=".seer_eslint_",
            dir=str(ESLINT_RUNNER),
        ) as temp_dir:
            temp_path = Path(temp_dir)
            source_path = temp_path / f"sample{extension}"

            source_path.write_text(source_code, encoding="utf-8")

            result = subprocess.run(
                [
                    "node",
                    str(ESLINT_EXECUTABLE),
                    "--no-config-lookup",
                    "--config",
                    str(ESLINT_RUNNER / "eslint.config.mjs"),
                    "--format",
                    "json",
                    str(source_path),
                ],
                cwd=str(ESLINT_RUNNER),
                capture_output=True,
                text=True,
                timeout=ESLINT_TIMEOUT_SECONDS,
                check=False,
            )

            if result.returncode not in (0, 1):
                return StaticAnalysisResponse(
                    analyzer="eslint",
                    status="failed",
                    findings=[],
                    total_findings=0,
                    error=result.stderr.strip() or "ESLint analysis failed.",
                )

            output = json.loads(result.stdout or "[]")

            findings = []

            for file_result in output:
                for message in file_result.get("messages", []):
                    findings.append(
                        StaticAnalysisFinding(
                            analyzer="eslint",
                            filename=filename,
                            rule=message.get("ruleId") or "PARSER",
                            message=message.get("message", "No message provided."),
                            line=message.get("line") or 1,
                            column=message.get("column") or 1,
                            end_line=message.get("endLine"),
                            end_column=message.get("endColumn"),
                        )
                    )

            return StaticAnalysisResponse(
                analyzer="eslint",
                status="completed",
                findings=findings,
                total_findings=len(findings),
            )

    except subprocess.TimeoutExpired:
        return StaticAnalysisResponse(
            analyzer="eslint",
            status="failed",
            findings=[],
            total_findings=0,
            error="ESLint analysis timed out.",
        )

    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        return StaticAnalysisResponse(
            analyzer="eslint",
            status="failed",
            findings=[],
            total_findings=0,
            error=f"ESLint analysis error: {type(exc).__name__}",
        )
