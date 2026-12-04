import io
import json
import urllib.error

import pytest

from arsis.core.config import Settings
from arsis.core.errors import DomainError
from arsis.issues.schemas import IssueCreateRequest
from arsis.issues.service import GitHubIssuesService


class _Response:
    def __init__(self, payload: object) -> None:
        self._stream = io.BytesIO(json.dumps(payload).encode("utf-8"))

    def __enter__(self) -> io.BytesIO:
        return self._stream

    def __exit__(self, *_args: object) -> None:
        self._stream.close()


def test_create_posts_an_issue_with_personal_token(monkeypatch) -> None:
    captured: dict[str, object] = {}

    def fake_urlopen(request, timeout: int):
        captured["url"] = request.full_url
        captured["authorization"] = request.get_header("Authorization")
        captured["body"] = json.loads(request.data)
        captured["timeout"] = timeout
        return _Response({"number": 42, "html_url": "https://github.com/sdemarch/Arsis/issues/42"})

    monkeypatch.setattr("arsis.issues.service.urllib.request.urlopen", fake_urlopen)

    issue = GitHubIssuesService().create(
        IssueCreateRequest(title="Titolo", body="Descrizione"),
        Settings(github_issues_token="github_pat_test", github_issues_repository="sdemarch/Arsis"),
    )

    assert issue.number == 42
    assert captured == {
        "url": "https://api.github.com/repos/sdemarch/Arsis/issues",
        "authorization": "Bearer github_pat_test",
        "body": {"title": "Titolo", "body": "Descrizione"},
        "timeout": 15,
    }


def test_create_requires_a_configured_token() -> None:
    with pytest.raises(DomainError) as error:
        GitHubIssuesService().create(
            IssueCreateRequest(title="Titolo", body="Descrizione"), Settings()
        )

    assert error.value.code == "GITHUB_ISSUES_NOT_CONFIGURED"
    assert error.value.status_code == 503


def test_create_translates_github_rejection(monkeypatch) -> None:
    def fake_urlopen(request, timeout: int):
        raise urllib.error.HTTPError(request.full_url, 403, "Forbidden", {}, None)

    monkeypatch.setattr("arsis.issues.service.urllib.request.urlopen", fake_urlopen)

    with pytest.raises(DomainError) as error:
        GitHubIssuesService().create(
            IssueCreateRequest(title="Titolo", body="Descrizione"),
            Settings(github_issues_token="github_pat_test"),
        )

    assert error.value.code == "GITHUB_ISSUE_REJECTED"
    assert error.value.status_code == 502
