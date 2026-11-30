from typing import Literal

from pydantic import BaseModel

from app.schemas.ai_review import AIReviewResponse
from app.schemas.github import PullRequestMetadata
from app.schemas.static_analysis import StaticAnalysisResponse
from app.schemas.verification import VerificationResponse


class AnalysisSummary(BaseModel):
    files_received: int
    files_retrieved: int
    files_skipped: int
    files_analyzed: int
    total_source_bytes: int


class ReviewAnalysisResponse(BaseModel):
    pull_request: PullRequestMetadata
    summary: AnalysisSummary

    static_analysis: list[StaticAnalysisResponse]

    ai_review_status: Literal["completed", "unavailable"]
    ai_review: AIReviewResponse | None = None
    ai_review_error: str | None = None

    verification: VerificationResponse
