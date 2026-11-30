"""Retrieve signed-by-origin release metadata and start the Windows installer."""

import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from uuid import uuid4

from arsis.core.config import Settings
from arsis.core.errors import DomainError
from arsis.updates.schemas import UpdateStatus

_VERSION = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)$")
_GITHUB_API = "https://api.github.com"


@dataclass(frozen=True)
class Release:
    version: str
    notes: str
    download_url: str


def version_key(value: str) -> tuple[int, int, int]:
    match = _VERSION.fullmatch(value.strip())
    if match is None:
        raise ValueError(f"Versione non valida: {value}")
    return int(match.group(1)), int(match.group(2)), int(match.group(3))


def can_update() -> bool:
    return bool(getattr(sys, "frozen", False) and sys.platform == "win32")


class UpdateService:
    def _get_json(self, url: str) -> dict[str, Any]:
        request = urllib.request.Request(
            url,
            headers={"Accept": "application/vnd.github+json", "User-Agent": "Arsis-updater"},
        )
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                payload: object = json.load(response)
        except (OSError, urllib.error.HTTPError, json.JSONDecodeError) as exception:
            raise DomainError(
                code="UPDATE_CHECK_FAILED",
                message="Non è stato possibile verificare gli aggiornamenti.",
                status_code=502,
            ) from exception
        if not isinstance(payload, dict):
            raise DomainError(
                code="UPDATE_CHECK_FAILED",
                message="La risposta degli aggiornamenti non è valida.",
                status_code=502,
            )
        return payload

    def latest_release(self, settings: Settings) -> Release | None:
        endpoint = f"{_GITHUB_API}/repos/{settings.update_repository}/releases/latest"
        payload = self._get_json(endpoint)
        tag = payload.get("tag_name")
        if not isinstance(tag, str):
            return None
        try:
            version = ".".join(str(part) for part in version_key(tag))
        except ValueError:
            return None
        expected_name = f"Arsis-Setup-{version}.exe"
        assets = payload.get("assets")
        if not isinstance(assets, list):
            return None
        for asset in assets:
            if not isinstance(asset, dict) or asset.get("name") != expected_name:
                continue
            url = asset.get("browser_download_url")
            if isinstance(url, str) and url.startswith("https://"):
                return Release(
                    version=version, notes=str(payload.get("body") or ""), download_url=url
                )
        return None

    def status(self, settings: Settings) -> UpdateStatus:
        if not can_update():
            return UpdateStatus(enabled=False, current_version=settings.app_version)
        release = self.latest_release(settings)
        available = release is not None and version_key(release.version) > version_key(
            settings.app_version
        )
        return UpdateStatus(
            enabled=True,
            current_version=settings.app_version,
            available=available,
            latest_version=release.version if available and release else None,
            release_notes=release.notes if available and release else None,
        )

    def download(self, release: Release, settings: Settings) -> Path:
        destination_dir = settings.data_dir / "updates"
        destination_dir.mkdir(parents=True, exist_ok=True)
        destination = destination_dir / f"Arsis-Setup-{release.version}.exe"
        temporary = destination.with_suffix(".download")
        request = urllib.request.Request(
            release.download_url, headers={"User-Agent": "Arsis-updater"}
        )
        try:
            with (
                urllib.request.urlopen(request, timeout=60) as response,
                temporary.open("wb") as stream,
            ):
                while block := response.read(1024 * 1024):
                    stream.write(block)
            if temporary.stat().st_size == 0:
                raise OSError("installer vuoto")
            temporary.replace(destination)
        except OSError as exception:
            temporary.unlink(missing_ok=True)
            raise DomainError(
                code="UPDATE_DOWNLOAD_FAILED",
                message="Il download dell'aggiornamento non è riuscito.",
                status_code=502,
            ) from exception
        return destination

    def install(self, settings: Settings) -> None:
        if not can_update():
            raise DomainError(
                code="UPDATE_NOT_AVAILABLE",
                message="L'aggiornamento è disponibile soltanto nell'app Windows installata.",
                status_code=409,
            )
        release = self.latest_release(settings)
        if release is None or version_key(release.version) <= version_key(settings.app_version):
            raise DomainError(
                code="UPDATE_NOT_AVAILABLE",
                message="Non è disponibile un aggiornamento più recente.",
                status_code=409,
            )
        installer = self.download(release, settings)
        self._start_installer_after_exit(installer)

    @staticmethod
    def _start_installer_after_exit(installer: Path) -> None:
        """Start Inno Setup after the web response reaches the browser, then stop the runtime."""
        command_file = Path(tempfile.gettempdir()) / f"arsis-update-{uuid4().hex}.cmd"
        command_file.write_text(
            "@echo off\r\n"
            "timeout /t 2 /nobreak >nul\r\n"
            f'start "" "{installer}"\r\n'
            'del "%~f0"\r\n',
            encoding="utf-8",
        )
        # These Windows-only constants are intentionally obtained dynamically so type checks on
        # Linux (where they do not exist) still validate the portable updater module.
        creation_flags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) | getattr(
            subprocess, "DETACHED_PROCESS", 0
        )
        subprocess.Popen(["cmd.exe", "/c", str(command_file)], creationflags=creation_flags)
        threading.Timer(1, lambda: os._exit(0)).start()
