from fastapi import APIRouter, HTTPException

from app.schemas.github import PullRequestRequest
from app.schemas.review import ReviewAnalysisResponse
from app.services.analysis_service import AnalysisService

router = APIRouter(tags=["Review"])


@router.post(
    "/analyze",
    response_model=ReviewAnalysisResponse,
)
async def analyze_pull_request(
    request: PullRequestRequest,
) -> ReviewAnalysisResponse:
    service = AnalysisService()

    try:
        return await service.analyze_pull_request(request.pr_url)

    except HTTPException:
        raise

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="An unexpected error occurred during code review.",
        ) from exc
