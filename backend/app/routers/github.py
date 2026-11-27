from fastapi import APIRouter, HTTPException

from app.schemas.github import PullRequestRequest, PullRequestResponse
from app.services.github_service import GitHubService, GitHubServiceError

router = APIRouter(tags=["GitHub"])


@router.post("/preview", response_model=PullRequestResponse)
async def preview_pull_request(
    request: PullRequestRequest,
) -> PullRequestResponse:
    service = GitHubService()

    try:
        return await service.get_pull_request(request.pr_url)

    except GitHubServiceError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail=exc.message,
        ) from exc
