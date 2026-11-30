from fastapi import APIRouter

from app.schemas.github import (
    PullRequestRequest,
    PullRequestResponse,
)
from app.services.github_service import GitHubService

router = APIRouter(tags=["GitHub"])


@router.post(
    "/preview",
    response_model=PullRequestResponse,
)
async def preview_pull_request(
    request: PullRequestRequest,
) -> PullRequestResponse:
    service = GitHubService()

    return await service.get_pull_request(request.pr_url)
