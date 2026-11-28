from typing import Literal

from pydantic import BaseModel, Field


class AIReviewFinding(BaseModel):
    filename: str = Field(description="Path of the affected file")
    severity: Literal["critical", "high", "medium", "low"]
    category: Literal[
        "bug",
        "security",
        "performance",
        "code_quality",
        "maintainability",
    ]
    title: str = Field(description="Short description of the issue")
    description: str = Field(description="Explain the problem and why it matters")
    line_start: int | None = Field(
        default=None,
        description="Starting line number in the changed file, if identifiable",
    )
    line_end: int | None = Field(
        default=None,
        description="Ending line number, if identifiable",
    )
    recommendation: str = Field(description="A practical suggested fix")
    confidence: float = Field(
        ge=0.0,
        le=1.0,
        description="Confidence score between 0 and 1",
    )
    evidence: str = Field(description="Relevant code evidence supporting the finding")


class AIReviewResponse(BaseModel):
    summary: str
    findings: list[AIReviewFinding]
    files_reviewed: int
    overall_risk: Literal["critical", "high", "medium", "low", "none"]
