from app.schemas.ai_review import AIReviewResponse
from app.schemas.static_analysis import StaticAnalysisResponse
from app.schemas.verification import (
    VerificationResponse,
    VerifiedFinding,
)

CATEGORY_RULES = {
    "bug": {
        "F821",
        "E999",
        "no-undef",
    },
    "code_quality": {
        "F401",
        "F841",
        "no-unused-vars",
        "@typescript-eslint/no-unused-vars",
    },
    "maintainability": {
        "F401",
        "F841",
        "no-unused-vars",
        "@typescript-eslint/no-unused-vars",
    },
}

LINE_TOLERANCE = 5


def is_matching_finding(
    ai_finding,
    static_finding,
) -> bool:
    if ai_finding.filename != static_finding.filename:
        return False

    if ai_finding.line_start is None:
        return False

    compatible_rules = CATEGORY_RULES.get(
        ai_finding.category,
        set(),
    )

    if static_finding.rule not in compatible_rules:
        return False

    return abs(ai_finding.line_start - static_finding.line) <= LINE_TOLERANCE


def verify_findings(
    ai_review: AIReviewResponse,
    static_results: list[StaticAnalysisResponse],
) -> VerificationResponse:
    all_static_findings = [
        finding
        for result in static_results
        if result.status == "completed"
        for finding in result.findings
    ]

    verified_findings = []

    for ai_finding in ai_review.findings:
        matching_evidence = [
            static_finding
            for static_finding in all_static_findings
            if is_matching_finding(
                ai_finding,
                static_finding,
            )
        ]

        if matching_evidence:
            status = "SUPPORTED"
            explanation = (
                "A compatible static-analysis finding was detected "
                "in the same file near the AI-reported line. "
                "This corroborates the finding but does not prove "
                "the issue is exploitable."
            )
        else:
            status = "UNVERIFIED"
            explanation = (
                "No matching static-analysis evidence was found. "
                "This does not mean the AI finding is incorrect; "
                "the static analyzers may not detect this issue."
            )

        verified_findings.append(
            VerifiedFinding(
                finding=ai_finding,
                verification_status=status,
                supporting_evidence=matching_evidence,
                explanation=explanation,
            )
        )

    supported_count = sum(item.verification_status == "SUPPORTED" for item in verified_findings)

    unverified_count = sum(item.verification_status == "UNVERIFIED" for item in verified_findings)

    conflicting_count = sum(item.verification_status == "CONFLICTING" for item in verified_findings)

    return VerificationResponse(
        findings=verified_findings,
        total_findings=len(verified_findings),
        supported_count=supported_count,
        unverified_count=unverified_count,
        conflicting_count=conflicting_count,
    )
