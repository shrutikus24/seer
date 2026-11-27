from pydantic import BaseModel, Field


class PullRequestRequest(BaseModel):
    pr_url: str = Field(
        ...,
        description="Public GitHub pull request URL",
        examples=["https://github.com/psf/requests/pull/1"],
    )


class ChangedFile(BaseModel):
    filename: str
    status: str
    additions: int
    deletions: int
    changes: int
    patch: str | None = None
    patch_available: bool


class PullRequestMetadata(BaseModel):
    repository: str
    number: int
    title: str
    description: str | None = None
    author: str
    state: str
    html_url: str
    base_branch: str
    head_branch: str
    additions: int
    deletions: int
    changed_files: int


class PullRequestResponse(BaseModel):
    pull_request: PullRequestMetadata
    files: list[ChangedFile]
    files_returned: int
    analysis_ready: bool