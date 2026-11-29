import base64
from unittest.mock import AsyncMock

import pytest

from app.schemas.github import (
    ChangedFile,
    PullRequestMetadata,
    PullRequestResponse,
)
from app.services.github_service import GitHubService


class FakeResponse:
    def __init__(self, status_code: int, data: dict):
        self.status_code = status_code
        self._data = data

    def json(self):
        return self._data


class FakeAsyncClient:
    def __init__(self, responses=None, **kwargs):
        self.responses = list(responses or [])
        self.requested_urls = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_value, traceback):
        return None

    async def get(self, url, **kwargs):
        self.requested_urls.append(url)

        if not self.responses:
            raise AssertionError("No fake response available.")

        return self.responses.pop(0)


def make_changed_file(
    filename: str,
    status: str = "modified",
) -> ChangedFile:
    return ChangedFile(
        filename=filename,
        status=status,
        additions=1,
        deletions=0,
        changes=1,
        patch="+ test",
        patch_available=True,
    )


def make_pull_request(files: list[ChangedFile]) -> PullRequestResponse:
    metadata = PullRequestMetadata(
        repository="test-owner/test-repo",
        number=123,
        title="Test pull request",
        description="Test description",
        author="test-user",
        state="open",
        html_url="https://github.com/test-owner/test-repo/pull/123",
        base_branch="main",
        head_branch="feature",
        head_sha="abc123",
        additions=10,
        deletions=2,
        changed_files=len(files),
    )

    return PullRequestResponse(
        pull_request=metadata,
        files=files,
        files_returned=len(files),
        analysis_ready=len(files) > 0,
    )


def make_github_file_response(content: bytes) -> FakeResponse:
    encoded_content = base64.b64encode(content).decode("ascii")

    return FakeResponse(
        status_code=200,
        data={
            "type": "file",
            "size": len(content),
            "encoding": "base64",
            "content": encoded_content,
        },
    )


def prepare_service(monkeypatch, files, responses):
    service = GitHubService()

    service.get_pull_request = AsyncMock(return_value=make_pull_request(files))

    fake_client = FakeAsyncClient(responses)

    monkeypatch.setattr(
        "app.services.github_service.httpx.AsyncClient",
        lambda **kwargs: fake_client,
    )

    return service, fake_client


@pytest.mark.anyio
async def test_retrieves_and_decodes_source_code(monkeypatch):
    source_code = b"print('Hello from SEER')\n"

    files = [
        make_changed_file("app.py"),
    ]

    responses = [
        make_github_file_response(source_code),
    ]

    service, fake_client = prepare_service(
        monkeypatch,
        files,
        responses,
    )

    result = await service.get_pull_request_source(
        "https://github.com/test-owner/test-repo/pull/123"
    )

    assert result.repository == "test-owner/test-repo"
    assert result.pull_request_number == 123
    assert result.head_sha == "abc123"

    assert result.files_retrieved == 1
    assert result.files_skipped == 0

    assert result.files[0].filename == "app.py"
    assert result.files[0].source_code == ("print('Hello from SEER')\n")
    assert result.files[0].retrieval_status == "retrieved"

    assert "ref=abc123" in fake_client.requested_urls[0]


@pytest.mark.anyio
async def test_deleted_file_is_skipped_without_api_request(monkeypatch):
    files = [
        make_changed_file(
            "deleted.py",
            status="removed",
        ),
    ]

    service, fake_client = prepare_service(
        monkeypatch,
        files,
        [],
    )

    result = await service.get_pull_request_source(
        "https://github.com/test-owner/test-repo/pull/123"
    )

    assert result.files_retrieved == 0
    assert result.files_skipped == 1

    assert result.files[0].retrieval_status == "deleted"
    assert result.files[0].source_code is None

    assert len(fake_client.requested_urls) == 0


@pytest.mark.anyio
async def test_binary_file_is_not_decoded(monkeypatch):
    binary_content = b"\xff\xfe\x00\x80"

    files = [
        make_changed_file("image.py"),
    ]

    responses = [
        make_github_file_response(binary_content),
    ]

    service, _ = prepare_service(
        monkeypatch,
        files,
        responses,
    )

    result = await service.get_pull_request_source(
        "https://github.com/test-owner/test-repo/pull/123"
    )

    assert result.files_retrieved == 0
    assert result.files_skipped == 1

    assert result.files[0].retrieval_status == "binary"
    assert result.files[0].source_code is None


@pytest.mark.anyio
async def test_oversized_file_is_skipped(monkeypatch):
    files = [
        make_changed_file("large.py"),
    ]

    responses = [
        FakeResponse(
            status_code=200,
            data={
                "type": "file",
                "size": 600_000,
                "encoding": "base64",
                "content": "",
            },
        ),
    ]

    service, _ = prepare_service(
        monkeypatch,
        files,
        responses,
    )

    result = await service.get_pull_request_source(
        "https://github.com/test-owner/test-repo/pull/123"
    )

    assert result.files_retrieved == 0
    assert result.files_skipped == 1

    assert result.files[0].retrieval_status == "too_large"
    assert result.files[0].source_code is None


@pytest.mark.anyio
async def test_total_source_size_limit_is_enforced(monkeypatch):
    source_content = b"a" * 400_000

    files = [
        make_changed_file("first.py"),
        make_changed_file("second.py"),
        make_changed_file("third.py"),
    ]

    responses = [
        make_github_file_response(source_content),
        make_github_file_response(source_content),
        make_github_file_response(source_content),
    ]

    service, _ = prepare_service(
        monkeypatch,
        files,
        responses,
    )

    result = await service.get_pull_request_source(
        "https://github.com/test-owner/test-repo/pull/123"
    )

    assert result.files_retrieved == 2
    assert result.files_skipped == 1

    assert result.total_source_bytes == 800_000

    assert result.files[0].retrieval_status == "retrieved"
    assert result.files[1].retrieval_status == "retrieved"
    assert result.files[2].retrieval_status == "too_large"


@pytest.mark.anyio
async def test_github_api_error_is_reported(monkeypatch):
    files = [
        make_changed_file("app.py"),
    ]

    responses = [
        FakeResponse(
            status_code=403,
            data={
                "message": "API rate limit exceeded",
            },
        ),
    ]

    service, _ = prepare_service(
        monkeypatch,
        files,
        responses,
    )

    result = await service.get_pull_request_source(
        "https://github.com/test-owner/test-repo/pull/123"
    )

    assert result.files_retrieved == 0
    assert result.files_skipped == 1

    assert result.files[0].retrieval_status == "failed"
    assert "403" in result.files[0].error
