from typing import Literal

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
    head_sha: str
    additions: int
    deletions: int
    changed_files: int


class PullRequestResponse(BaseModel):
    pull_request: PullRequestMetadata
    files: list[ChangedFile]
    files_returned: int
    analysis_ready: bool


class SourceCodeFile(BaseModel):
    filename: str
    status: str
    source_code: str | None = None
    retrieval_status: Literal[
        "retrieved",
        "deleted",
        "too_large",
        "binary",
        "unsupported",
        "failed",
    ]
    error: str | None = None


class SourceCodeResponse(BaseModel):
    repository: str
    pull_request_number: int
    head_sha: str
    files: list[SourceCodeFile]
    files_retrieved: int
    files_skipped: int
    total_source_bytes: int
