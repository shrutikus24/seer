import base64
import binascii
import re
from urllib.parse import quote

import httpx
from fastapi import HTTPException

from app.config import get_settings
from app.schemas.github import (
    ChangedFile,
    PullRequestMetadata,
    PullRequestResponse,
    SourceCodeFile,
    SourceCodeResponse,
)

GITHUB_API_URL = "https://api.github.com"

MAX_FILES = 300
MAX_PATCH_LENGTH = 20_000

MAX_SOURCE_FILES = 30
MAX_SOURCE_FILE_SIZE = 500_000
MAX_TOTAL_SOURCE_SIZE = 1_000_000

REQUEST_TIMEOUT = httpx.Timeout(20.0, connect=10.0)


class GitHubService:
    def __init__(self):
        self.settings = get_settings()

    def _get_headers(self) -> dict[str, str]:
        headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }

        if self.settings.github_token:
            headers["Authorization"] = f"Bearer {self.settings.github_token}"

        return headers

    def parse_pull_request_url(
        self,
        pr_url: str,
    ) -> tuple[str, str, int]:
        pattern = (
            r"^https?://github\.com/"
            r"([^/]+)/([^/]+)/pull/(\d+)/?$"
        )

        match = re.match(pattern, pr_url.strip())

        if not match:
            raise HTTPException(
                status_code=400,
                detail="Invalid GitHub pull request URL.",
            )

        owner, repo, number = match.groups()

        return owner, repo, int(number)

    async def get_pull_request(
        self,
        pr_url: str,
    ) -> PullRequestResponse:
        owner, repo, number = self.parse_pull_request_url(pr_url)
        headers = self._get_headers()

        try:
            async with httpx.AsyncClient(
                headers=headers,
                timeout=REQUEST_TIMEOUT,
                follow_redirects=False,
            ) as client:
                url = f"{GITHUB_API_URL}/repos/{owner}/{repo}/pulls/{number}"

                response = await client.get(url)
                self._handle_response_error(response)

                pull_data = response.json()

                files = await self._get_changed_files(
                    client=client,
                    owner=owner,
                    repo=repo,
                    number=number,
                )

        except httpx.TimeoutException as exc:
            raise HTTPException(
                status_code=504,
                detail="GitHub API request timed out.",
            ) from exc

        except httpx.RequestError as exc:
            raise HTTPException(
                status_code=502,
                detail="Unable to connect to GitHub API.",
            ) from exc

        metadata = PullRequestMetadata(
            repository=f"{owner}/{repo}",
            number=number,
            title=pull_data["title"],
            description=pull_data.get("body"),
            author=pull_data["user"]["login"],
            state=pull_data["state"],
            html_url=pull_data["html_url"],
            base_branch=pull_data["base"]["ref"],
            head_branch=pull_data["head"]["ref"],
            head_sha=pull_data["head"]["sha"],
            additions=pull_data.get("additions", 0),
            deletions=pull_data.get("deletions", 0),
            changed_files=pull_data.get("changed_files", len(files)),
        )

        return PullRequestResponse(
            pull_request=metadata,
            files=files,
            files_returned=len(files),
            analysis_ready=len(files) > 0,
        )

    async def get_pull_request_source(
        self,
        pr_url: str,
    ) -> SourceCodeResponse:
        pull_request = await self.get_pull_request(pr_url)

        metadata = pull_request.pull_request
        owner, repo, _ = self.parse_pull_request_url(pr_url)

        source_files: list[SourceCodeFile] = []
        files_skipped = 0
        total_source_bytes = 0
        retrieval_attempts = 0

        supported_extensions = (
            ".py",
            ".js",
            ".jsx",
            ".ts",
            ".tsx",
            ".mjs",
            ".cjs",
            ".mts",
            ".cts",
        )

        async with httpx.AsyncClient(
            headers=self._get_headers(),
            timeout=REQUEST_TIMEOUT,
            follow_redirects=False,
        ) as client:
            for changed_file in pull_request.files:
                if changed_file.status == "removed":
                    source_files.append(
                        SourceCodeFile(
                            filename=changed_file.filename,
                            status=changed_file.status,
                            source_code=None,
                            retrieval_status="deleted",
                            error="File was deleted in this pull request.",
                        )
                    )
                    files_skipped += 1
                    continue

                if not changed_file.filename.lower().endswith(supported_extensions):
                    source_files.append(
                        SourceCodeFile(
                            filename=changed_file.filename,
                            status=changed_file.status,
                            source_code=None,
                            retrieval_status="unsupported",
                            error="File type is not supported for analysis.",
                        )
                    )
                    files_skipped += 1
                    continue

                if retrieval_attempts >= MAX_SOURCE_FILES:
                    files_skipped += 1
                    continue

                retrieval_attempts += 1

                encoded_path = quote(
                    changed_file.filename,
                    safe="/",
                )

                url = (
                    f"{GITHUB_API_URL}/repos/{owner}/{repo}"
                    f"/contents/{encoded_path}"
                    f"?ref={metadata.head_sha}"
                )

                try:
                    response = await client.get(url)

                    if response.status_code != 200:
                        source_files.append(
                            SourceCodeFile(
                                filename=changed_file.filename,
                                status=changed_file.status,
                                source_code=None,
                                retrieval_status="failed",
                                error=(f"GitHub API returned status {response.status_code}."),
                            )
                        )
                        files_skipped += 1
                        continue

                    data = response.json()

                    if data.get("type") != "file":
                        source_files.append(
                            SourceCodeFile(
                                filename=changed_file.filename,
                                status=changed_file.status,
                                source_code=None,
                                retrieval_status="unsupported",
                                error="GitHub response is not a regular file.",
                            )
                        )
                        files_skipped += 1
                        continue

                    if data.get("size", 0) > MAX_SOURCE_FILE_SIZE:
                        source_files.append(
                            SourceCodeFile(
                                filename=changed_file.filename,
                                status=changed_file.status,
                                source_code=None,
                                retrieval_status="too_large",
                                error="File exceeds the 500 KB limit.",
                            )
                        )
                        files_skipped += 1
                        continue

                    if data.get("encoding") != "base64":
                        source_files.append(
                            SourceCodeFile(
                                filename=changed_file.filename,
                                status=changed_file.status,
                                source_code=None,
                                retrieval_status="unsupported",
                                error="GitHub returned an unsupported encoding.",
                            )
                        )
                        files_skipped += 1
                        continue

                    try:
                        encoded = "".join(data.get("content", "").split())

                        decoded = base64.b64decode(
                            encoded,
                            validate=True,
                        )

                        source_code = decoded.decode("utf-8")

                    except (
                        binascii.Error,
                        UnicodeDecodeError,
                        ValueError,
                    ):
                        source_files.append(
                            SourceCodeFile(
                                filename=changed_file.filename,
                                status=changed_file.status,
                                source_code=None,
                                retrieval_status="binary",
                                error="File is not valid UTF-8 text.",
                            )
                        )
                        files_skipped += 1
                        continue

                    size = len(decoded)

                    if size > MAX_SOURCE_FILE_SIZE:
                        source_files.append(
                            SourceCodeFile(
                                filename=changed_file.filename,
                                status=changed_file.status,
                                source_code=None,
                                retrieval_status="too_large",
                                error="Decoded file exceeds 500 KB.",
                            )
                        )
                        files_skipped += 1
                        continue

                    if total_source_bytes + size > MAX_TOTAL_SOURCE_SIZE:
                        source_files.append(
                            SourceCodeFile(
                                filename=changed_file.filename,
                                status=changed_file.status,
                                source_code=None,
                                retrieval_status="too_large",
                                error="Total source-code size limit reached.",
                            )
                        )
                        files_skipped += 1
                        continue

                    total_source_bytes += size

                    source_files.append(
                        SourceCodeFile(
                            filename=changed_file.filename,
                            status=changed_file.status,
                            source_code=source_code,
                            retrieval_status="retrieved",
                            error=None,
                        )
                    )

                except httpx.TimeoutException:
                    source_files.append(
                        SourceCodeFile(
                            filename=changed_file.filename,
                            status=changed_file.status,
                            source_code=None,
                            retrieval_status="failed",
                            error="GitHub source retrieval timed out.",
                        )
                    )
                    files_skipped += 1

                except httpx.RequestError:
                    source_files.append(
                        SourceCodeFile(
                            filename=changed_file.filename,
                            status=changed_file.status,
                            source_code=None,
                            retrieval_status="failed",
                            error="Unable to connect to GitHub API.",
                        )
                    )
                    files_skipped += 1

        files_retrieved = sum(item.retrieval_status == "retrieved" for item in source_files)

        return SourceCodeResponse(
            repository=metadata.repository,
            pull_request_number=metadata.number,
            head_sha=metadata.head_sha,
            files=source_files,
            files_retrieved=files_retrieved,
            files_skipped=files_skipped,
            total_source_bytes=total_source_bytes,
        )

    async def _get_changed_files(
        self,
        client: httpx.AsyncClient,
        owner: str,
        repo: str,
        number: int,
    ) -> list[ChangedFile]:
        files: list[ChangedFile] = []

        for page in range(1, 4):
            url = (
                f"{GITHUB_API_URL}/repos/{owner}/{repo}"
                f"/pulls/{number}/files"
                f"?per_page=100&page={page}"
            )

            response = await client.get(url)
            self._handle_response_error(response)

            page_files = response.json()

            if not page_files:
                break

            for file_data in page_files:
                patch = file_data.get("patch")

                if patch and len(patch) > MAX_PATCH_LENGTH:
                    patch = patch[:MAX_PATCH_LENGTH]

                files.append(
                    ChangedFile(
                        filename=file_data["filename"],
                        status=file_data["status"],
                        additions=file_data.get("additions", 0),
                        deletions=file_data.get("deletions", 0),
                        changes=file_data.get("changes", 0),
                        patch=patch,
                        patch_available=patch is not None,
                    )
                )

                if len(files) >= MAX_FILES:
                    return files[:MAX_FILES]

            if len(page_files) < 100:
                break

        return files[:MAX_FILES]

    @staticmethod
    def _handle_response_error(
        response: httpx.Response,
    ) -> None:
        if response.status_code == 404:
            raise HTTPException(
                status_code=404,
                detail="Pull request or repository not found.",
            )

        if response.status_code == 401:
            raise HTTPException(
                status_code=401,
                detail="GitHub authentication failed.",
            )

        if response.status_code == 403:
            raise HTTPException(
                status_code=403,
                detail="GitHub API access forbidden or rate limit exceeded.",
            )

        if response.status_code >= 400:
            raise HTTPException(
                status_code=502,
                detail=(f"GitHub API returned status {response.status_code}."),
            )
