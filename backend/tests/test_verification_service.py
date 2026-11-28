from app.schemas.ai_review import (
    AIReviewFinding,
    AIReviewResponse,
)
from app.schemas.static_analysis import (
    StaticAnalysisFinding,
    StaticAnalysisResponse,
)
from app.services.verification_service import verify_findings


def make_ai_finding(
    category="code_quality",
    filename="sample.py",
    line_start=10,
):
    return AIReviewFinding(
        filename=filename,
        severity="medium",
        category=category,
        title="Potential code issue",
        description="A potential issue was identified.",
        line_start=line_start,
        line_end=line_start,
        recommendation="Review and fix the issue.",
        confidence=0.9,
        evidence="sample evidence",
    )


def make_ai_review(findings):
    return AIReviewResponse(
        summary="Test review",
        findings=findings,
        files_reviewed=1,
        overall_risk="medium" if findings else "none",
    )


def make_static_result(
    status="completed",
    findings=None,
    analyzer="ruff",
):
    findings = findings or []

    return StaticAnalysisResponse(
        analyzer=analyzer,
        status=status,
        findings=findings,
        total_findings=len(findings),
    )


def make_static_finding(
    rule="F401",
    filename="sample.py",
    line=10,
):
    return StaticAnalysisFinding(
        analyzer="ruff",
        filename=filename,
        rule=rule,
        message="Unused import",
        line=line,
        column=1,
    )


def test_matching_static_finding_is_supported():
    ai_review = make_ai_review([make_ai_finding()])

    static_result = make_static_result(findings=[make_static_finding()])

    result = verify_findings(
        ai_review,
        [static_result],
    )

    assert result.total_findings == 1
    assert result.supported_count == 1
    assert result.unverified_count == 0
    assert result.findings[0].verification_status == "SUPPORTED"


def test_missing_static_evidence_is_unverified():
    ai_review = make_ai_review([make_ai_finding(category="security")])

    static_result = make_static_result(findings=[make_static_finding(rule="F401")])

    result = verify_findings(
        ai_review,
        [static_result],
    )

    assert result.supported_count == 0
    assert result.unverified_count == 1
    assert result.findings[0].verification_status == "UNVERIFIED"


def test_failed_analysis_is_not_used_as_evidence():
    ai_review = make_ai_review([make_ai_finding()])

    static_result = make_static_result(
        status="failed",
        findings=[make_static_finding()],
    )

    result = verify_findings(
        ai_review,
        [static_result],
    )

    assert result.supported_count == 0
    assert result.unverified_count == 1


def test_unsupported_analysis_is_not_used_as_evidence():
    ai_review = make_ai_review([make_ai_finding()])

    static_result = make_static_result(
        status="unsupported",
        findings=[make_static_finding()],
        analyzer="none",
    )

    result = verify_findings(
        ai_review,
        [static_result],
    )

    assert result.supported_count == 0
    assert result.unverified_count == 1


def test_different_file_does_not_support_finding():
    ai_review = make_ai_review([make_ai_finding(filename="sample.py")])

    static_result = make_static_result(findings=[make_static_finding(filename="other.py")])

    result = verify_findings(
        ai_review,
        [static_result],
    )

    assert result.supported_count == 0
    assert result.unverified_count == 1
