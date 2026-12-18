from arsis.core.config import Settings
from arsis.updates.service import UpdateService, version_key


def test_version_key_accepts_release_tag() -> None:
    assert version_key("v1.2.3") == (1, 2, 3)


def test_latest_release_uses_only_matching_windows_installer(monkeypatch) -> None:
    service = UpdateService()
    monkeypatch.setattr(
        service,
        "_get_json",
        lambda _url: {
            "tag_name": "v1.2.3",
            "body": "Novità",
            "assets": [
                {
                    "name": "source.zip",
                    "browser_download_url": "https://example.invalid/source.zip",
                },
                {
                    "name": "Arsis-Setup-1.2.3.exe",
                    "browser_download_url": "https://example.invalid/Arsis-Setup-1.2.3.exe",
                },
            ],
        },
    )

    release = service.latest_release(Settings())

    assert release is not None
    assert release.version == "1.2.3"
    assert release.notes == "Novità"


def test_status_hides_update_support_outside_installed_windows(monkeypatch) -> None:
    monkeypatch.setattr("arsis.updates.service.can_update", lambda: False)

    status = UpdateService().status(Settings(app_version="1.0.0"))

    assert status.enabled is False
    assert status.available is False
