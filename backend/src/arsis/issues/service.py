"""Create GitHub issues without exposing the user's token to the browser."""

import json
import urllib.error
import urllib.request

from arsis.core.config import Settings
from arsis.core.errors import DomainError
from arsis.issues.schemas import IssueCreateRequest, IssueResponse

_GITHUB_API = "https://api.github.com"


class GitHubIssuesService:
    def create(self, payload: IssueCreateRequest, settings: Settings) -> IssueResponse:
        token = settings.github_issues_token
        if not token:
            raise DomainError(
                code="GITHUB_ISSUES_NOT_CONFIGURED",
                message="Le segnalazioni GitHub non sono configurate.",
                status_code=503,
            )

        request = urllib.request.Request(
            f"{_GITHUB_API}/repos/{settings.github_issues_repository}/issues",
            data=json.dumps(payload.model_dump()).encode("utf-8"),
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
                "User-Agent": "Arsis-issue-reporter",
                "X-GitHub-Api-Version": "2022-11-28",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=15) as response:
                result: object = json.load(response)
        except urllib.error.HTTPError as exception:
            if exception.code in {401, 403, 404, 422}:
                raise DomainError(
                    code="GITHUB_ISSUE_REJECTED",
                    message=(
                        "GitHub ha rifiutato la segnalazione. "
                        "Verifica token e permessi sul repository."
                    ),
                    status_code=502,
                ) from exception
            raise DomainError(
                code="GITHUB_ISSUE_FAILED",
                message="Non è stato possibile aprire la segnalazione su GitHub.",
                status_code=502,
            ) from exception
        except (OSError, json.JSONDecodeError) as exception:
            raise DomainError(
                code="GITHUB_ISSUE_FAILED",
                message="Non è stato possibile contattare GitHub.",
                status_code=502,
            ) from exception

        if not isinstance(result, dict):
            raise DomainError(
                code="GITHUB_ISSUE_FAILED",
                message="La risposta di GitHub non è valida.",
                status_code=502,
            )
        number = result.get("number")
        url = result.get("html_url")
        if not isinstance(number, int) or not isinstance(url, str) or not url.startswith("https://"):
            raise DomainError(
                code="GITHUB_ISSUE_FAILED",
                message="La risposta di GitHub non contiene la segnalazione creata.",
                status_code=502,
            )
        return IssueResponse(number=number, url=url)
