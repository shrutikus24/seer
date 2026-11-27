import re

import httpx

from app.config import get_settings
from app.schemas.github import (
    ChangedFile,
    PullRequestMetadata,
    PullRequestResponse,
)

GITHUB_API_URL = "https://api.github.com"
MAX_FILES = 300
MAX_PATCH_LENGTH = 20_000


class GitHubServiceError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        self.message = message
        self.status_code = status_code
        super().__init__(message)


class GitHubService:
    def __init__(self):
        self.settings = get_settings()

    @staticmethod
    def parse_pull_request_url(pr_url: str) -> tuple[str, str, int]:
        pattern = (
            r"^https://github\.com/"
            r"([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)/"
            r"pull/([1-9][0-9]*)/?$"
        )

        match = re.match(pattern, pr_url.strip())

        if not match:
            raise GitHubServiceError(
                "Invalid GitHub pull request URL. "
                "Expected format: https://github.com/owner/repository/pull/123"
            )

        owner, repo, number = match.groups()

        if repo.endswith(".git"):
            raise GitHubServiceError("Use a GitHub pull request URL, not a repository clone URL.")

        return owner, repo, int(number)

    async def get_pull_request(self, pr_url: str) -> PullRequestResponse:
        owner, repo, number = self.parse_pull_request_url(pr_url)

        headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "SEER-Code-Review-Engine",
        }

        if self.settings.github_token:
            headers["Authorization"] = f"Bearer {self.settings.github_token}"

        timeout = httpx.Timeout(20.0, connect=10.0)

        async with httpx.AsyncClient(
            headers=headers,
            timeout=timeout,
            follow_redirects=False,
        ) as client:
            pull_url = f"{GITHUB_API_URL}/repos/{owner}/{repo}/pulls/{number}"

            try:
                pull_response = await client.get(pull_url)
                self._handle_response_error(pull_response)

                pull_data = pull_response.json()

                files = await self._get_changed_files(
                    client=client,
                    owner=owner,
                    repo=repo,
                    number=number,
                )

            except httpx.TimeoutException as exc:
                raise GitHubServiceError(
                    "GitHub API request timed out. Please try again.",
                    504,
                ) from exc

            except httpx.RequestError as exc:
                raise GitHubServiceError(
                    "Could not connect to GitHub. Check your internet connection.",
                    502,
                ) from exc

        metadata = PullRequestMetadata(
            repository=f"{owner}/{repo}",
            number=pull_data["number"],
            title=pull_data["title"],
            description=pull_data.get("body"),
            author=pull_data["user"]["login"],
            state=pull_data["state"],
            html_url=pull_data["html_url"],
            base_branch=pull_data["base"]["ref"],
            head_branch=pull_data["head"]["ref"],
            additions=pull_data["additions"],
            deletions=pull_data["deletions"],
            changed_files=pull_data["changed_files"],
        )

        return PullRequestResponse(
            pull_request=metadata,
            files=files,
            files_returned=len(files),
            analysis_ready=bool(files),
        )

    async def _get_changed_files(
        self,
        client: httpx.AsyncClient,
        owner: str,
        repo: str,
        number: int,
    ) -> list[ChangedFile]:
        collected_files: list[ChangedFile] = []

        for page in range(1, 4):
            url = (
                f"{GITHUB_API_URL}/repos/{owner}/{repo}/pulls/{number}/files"
                f"?per_page=100&page={page}"
            )

            response = await client.get(url)
            self._handle_response_error(response)

            page_files = response.json()

            if not page_files:
                break

            for file_data in page_files:
                patch = file_data.get("patch")

                if patch is not None:
                    patch = patch[:MAX_PATCH_LENGTH]

                collected_files.append(
                    ChangedFile(
                        filename=file_data["filename"],
                        status=file_data["status"],
                        additions=file_data["additions"],
                        deletions=file_data["deletions"],
                        changes=file_data["changes"],
                        patch=patch,
                        patch_available=patch is not None,
                    )
                )

                if len(collected_files) >= MAX_FILES:
                    return collected_files

        return collected_files

    @staticmethod
    def _handle_response_error(response: httpx.Response) -> None:
        if response.status_code == 404:
            raise GitHubServiceError(
                "Pull request not found. Check the URL and make sure the repository is public "
                "or your GitHub token has access.",
                404,
            )

        if response.status_code == 403:
            remaining = response.headers.get("X-RateLimit-Remaining")

            if remaining == "0":
                raise GitHubServiceError(
                    "GitHub API rate limit reached. Add a GitHub token in backend/.env "
                    "or try again later.",
                    429,
                )

            raise GitHubServiceError(
                "GitHub denied this request. The repository may require authentication.",
                403,
            )

        if response.status_code == 401:
            raise GitHubServiceError(
                "GitHub authentication failed. Check your GITHUB_TOKEN.",
                401,
            )

        if response.status_code >= 400:
            raise GitHubServiceError(
                f"GitHub API returned an error: HTTP {response.status_code}.",
                502,
            )
