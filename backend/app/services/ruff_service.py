import json
import subprocess
import sys
import tempfile
from pathlib import Path

from app.schemas.static_analysis import (
    StaticAnalysisFinding,
    StaticAnalysisResponse,
)

RUFF_TIMEOUT_SECONDS = 10
MAX_SOURCE_SIZE = 500_000


def analyze_python_file(
    filename: str,
    source_code: str,
) -> StaticAnalysisResponse:
    if len(source_code.encode("utf-8")) > MAX_SOURCE_SIZE:
        return StaticAnalysisResponse(
            analyzer="ruff",
            status="failed",
            findings=[],
            total_findings=0,
            error="Source file exceeds the 500 KB analysis limit.",
        )

    try:
        with tempfile.TemporaryDirectory(prefix="seer_ruff_") as temp_dir:
            temp_path = Path(temp_dir)
            source_path = temp_path / Path(filename).name

            source_path.write_text(source_code, encoding="utf-8")

            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "ruff",
                    "check",
                    "--output-format",
                    "json",
                    "--no-cache",
                    str(source_path),
                ],
                capture_output=True,
                text=True,
                timeout=RUFF_TIMEOUT_SECONDS,
                check=False,
            )

            if result.returncode not in (0, 1):
                return StaticAnalysisResponse(
                    analyzer="ruff",
                    status="failed",
                    findings=[],
                    total_findings=0,
                    error=result.stderr.strip() or "Ruff analysis failed.",
                )

            raw_findings = json.loads(result.stdout or "[]")

            findings = [
                StaticAnalysisFinding(
                    analyzer="ruff",
                    filename=filename,
                    rule=item.get("code") or "UNKNOWN",
                    message=item.get("message", "No message provided."),
                    line=item.get("location", {}).get("row", 1),
                    column=item.get("location", {}).get("column", 1),
                    end_line=item.get("end_location", {}).get("row"),
                    end_column=item.get("end_location", {}).get("column"),
                )
                for item in raw_findings
            ]

            return StaticAnalysisResponse(
                analyzer="ruff",
                status="completed",
                findings=findings,
                total_findings=len(findings),
            )

    except subprocess.TimeoutExpired:
        return StaticAnalysisResponse(
            analyzer="ruff",
            status="failed",
            findings=[],
            total_findings=0,
            error="Ruff analysis timed out.",
        )

    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        return StaticAnalysisResponse(
            analyzer="ruff",
            status="failed",
            findings=[],
            total_findings=0,
            error=f"Ruff analysis error: {type(exc).__name__}",
        )
