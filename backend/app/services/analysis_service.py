import logging

from fastapi import HTTPException

from app.schemas.review import (
    AnalysisSummary,
    ReviewAnalysisResponse,
)
from app.schemas.verification import VerificationResponse
from app.services.gemini_service import (
    GeminiReviewError,
    review_code,
)
from app.services.github_service import GitHubService
from app.services.static_analysis_service import analyze_files
from app.services.verification_service import verify_findings

logger = logging.getLogger(__name__)


class AnalysisService:
    def __init__(self):
        self.github_service = GitHubService()

    async def analyze_pull_request(
        self,
        pr_url: str,
    ) -> ReviewAnalysisResponse:

        # 1. Retrieve GitHub PR source files.
        source_result = await self.github_service.get_pull_request_source(pr_url)

        retrieved_files = [
            {
                "filename": file.filename,
                "source_code": file.source_code,
            }
            for file in source_result.files
            if file.retrieval_status == "retrieved" and file.source_code is not None
        ]

        if not retrieved_files:
            raise HTTPException(
                status_code=422,
                detail="No supported source files could be retrieved.",
            )

        # 2. Run deterministic static analysis.
        static_results = analyze_files(retrieved_files)

        # 3. Attempt Gemini AI review.
        ai_review = None
        ai_review_status = "unavailable"
        ai_review_error = None

        try:
            ai_review = await review_code(retrieved_files)
            ai_review_status = "completed"

        except GeminiReviewError:
            logger.warning("Gemini review unavailable. Continuing with static analysis results.")

            ai_review_error = (
                "AI review is temporarily unavailable. "
                "GitHub and static analysis results are still available."
            )

        # 4. Verify AI findings when AI review succeeds.
        if ai_review is not None:
            verification = verify_findings(
                ai_review,
                static_results,
            )
        else:
            verification = VerificationResponse(
                findings=[],
                total_findings=0,
                supported_count=0,
                unverified_count=0,
                conflicting_count=0,
            )

        # 5. Retrieve PR metadata.
        pull_request_result = await self.github_service.get_pull_request(pr_url)

        # 6. Build analysis summary.
        summary = AnalysisSummary(
            files_received=len(source_result.files),
            files_retrieved=source_result.files_retrieved,
            files_skipped=source_result.files_skipped,
            files_analyzed=len(retrieved_files),
            total_source_bytes=source_result.total_source_bytes,
        )

        # 7. Return results even when Gemini is unavailable.
        return ReviewAnalysisResponse(
            pull_request=pull_request_result.pull_request,
            summary=summary,
            static_analysis=static_results,
            ai_review_status=ai_review_status,
            ai_review=ai_review,
            ai_review_error=ai_review_error,
            verification=verification,
        )
