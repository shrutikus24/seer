from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.ai_review import AIReviewFinding
from app.schemas.static_analysis import StaticAnalysisFinding

VerificationStatus = Literal[
    "SUPPORTED",
    "UNVERIFIED",
    "CONFLICTING",
]


class VerifiedFinding(BaseModel):
    finding: AIReviewFinding
    verification_status: VerificationStatus
    supporting_evidence: list[StaticAnalysisFinding] = Field(default_factory=list)
    explanation: str


class VerificationResponse(BaseModel):
    findings: list[VerifiedFinding]
    total_findings: int
    supported_count: int
    unverified_count: int
    conflicting_count: int
