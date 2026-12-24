#!/usr/bin/env python3
"""Upload stable PDFs from a local folder to a user's private StudyVault inbox."""

from __future__ import annotations

import argparse
import getpass
import http.cookiejar
import json
import os
import shutil
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import (
    HTTPCookieProcessor,
    Request,
    build_opener,
)
from uuid import uuid4


class StudyVaultClient:
    def __init__(self, api_url: str, email: str, password: str) -> None:
        self.api_url = api_url.rstrip("/")
        self.email = email
        self.password = password
        cookies = http.cookiejar.CookieJar()
        self.opener = build_opener(HTTPCookieProcessor(cookies))
        self.access_token = self._login()
        self.password = ""

    def _json_request(self, path: str, data: bytes, content_type: str) -> dict:
        request = Request(
            f"{self.api_url}{path}",
            data=data,
            headers={"Content-Type": content_type},
            method="POST",
        )
        try:
            with self.opener.open(request, timeout=30) as response:
                return json.loads(response.read())
        except HTTPError as exc:
            message = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"StudyVault request failed ({exc.code}): {message}") from exc

    def _login(self) -> str:
        data = urlencode(
            {"username": self.email, "password": self.password}
        ).encode("utf-8")
        response = self._json_request(
            "/auth/login",
            data,
            "application/x-www-form-urlencoded",
        )
        return response["access_token"]

    def _refresh(self) -> None:
        response = self._json_request("/auth/refresh", b"", "application/json")
        self.access_token = response["access_token"]

    def logout(self) -> None:
        request = Request(
            f"{self.api_url}/auth/logout",
            data=b"",
            headers={"Authorization": f"Bearer {self.access_token}"},
            method="POST",
        )
        try:
            with self.opener.open(request, timeout=30):
                pass
        except HTTPError as exc:
            message = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"Logout failed ({exc.code}): {message}") from exc

    def upload_pdf(self, path: Path) -> dict:
        content = path.read_bytes()
        boundary = uuid4().hex
        filename = (
            path.name.replace("\\", "_")
            .replace('"', "_")
            .replace("\r", "_")
            .replace("\n", "_")
        )
        body = b"".join(
            [
                f"--{boundary}\r\n".encode(),
                (
                    'Content-Disposition: form-data; name="file"; '
                    f'filename="{filename}"\r\n'
                ).encode("utf-8"),
                b"Content-Type: application/pdf\r\n\r\n",
                content,
                f"\r\n--{boundary}--\r\n".encode(),
            ]
        )

        def send() -> dict:
            request = Request(
                f"{self.api_url}/personal-pdfs/inbox",
                data=body,
                headers={
                    "Authorization": f"Bearer {self.access_token}",
                    "Content-Type": f"multipart/form-data; boundary={boundary}",
                },
                method="POST",
            )
            with self.opener.open(request, timeout=120) as response:
                return json.loads(response.read())

        try:
            return send()
        except HTTPError as exc:
            if exc.code != 401:
                message = exc.read().decode("utf-8", errors="replace")
                raise RuntimeError(
                    f"Upload failed ({exc.code}): {message}"
                ) from exc
        self._refresh()
        return send()


def move_to_uploaded(path: Path, uploaded_dir: Path) -> Path:
    uploaded_dir.mkdir(parents=True, exist_ok=True)
    target = uploaded_dir / path.name
    while target.exists():
        target = uploaded_dir / f"{path.stem}-{uuid4().hex[:8]}{path.suffix}"
    return Path(shutil.move(str(path), str(target)))


def run(folder: Path, client: StudyVaultClient, interval: float) -> None:
    if not folder.is_dir():
        raise FileNotFoundError(f"Watch folder does not exist: {folder}")

    stable_files: dict[Path, tuple[int, int, int]] = {}
    uploaded_dir = folder / "Uploaded"
    print(f"Watching {folder} for PDFs. Press Ctrl+C to stop.")
    while True:
        for path in folder.glob("*.pdf"):
            if path.is_symlink() or not path.is_file():
                continue
            try:
                stat = path.stat()
            except OSError as exc:
                print(f"Cannot inspect {path.name}: {exc}")
                continue

            signature = (stat.st_size, stat.st_mtime_ns)
            previous = stable_files.get(path)
            stable_count = previous[2] + 1 if previous and previous[:2] == signature else 1
            stable_files[path] = (*signature, stable_count)
            if stable_count < 2:
                continue

            try:
                result = client.upload_pdf(path)
                destination = move_to_uploaded(path, uploaded_dir)
                stable_files.pop(path, None)
                print(
                    f"Uploaded {path.name} as {result['filename']} "
                    f"(PDF #{result['id']}); moved to {destination}"
                )
            except (OSError, RuntimeError, HTTPError, URLError) as exc:
                print(f"Could not upload {path.name}: {exc}")
                stable_files[path] = (*signature, 0)
        time.sleep(interval)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--folder",
        type=Path,
        default=Path.home() / "Documents" / "StudyVault" / "Incoming",
        help="Folder to watch (default: Documents/StudyVault/Incoming)",
    )
    parser.add_argument(
        "--api-url",
        default=os.environ.get(
            "STUDYVAULT_API_URL", "http://localhost:8000/api/v1"
        ),
        help="StudyVault API base URL",
    )
    parser.add_argument(
        "--interval",
        type=float,
        default=3,
        help="Seconds between scans (default: 3)",
    )
    args = parser.parse_args()
    args.folder.mkdir(parents=True, exist_ok=True)
    api = urlsplit(args.api_url)
    if api.scheme != "https" and api.hostname not in {
        "localhost",
        "127.0.0.1",
        "::1",
    }:
        parser.error("Use HTTPS for non-local API hosts; credentials must stay encrypted.")

    email = input("StudyVault email: ").strip()
    password = getpass.getpass("StudyVault password (not saved): ")
    client = StudyVaultClient(args.api_url, email, password)
    try:
        run(args.folder.resolve(), client, max(args.interval, 1))
    except KeyboardInterrupt:
        print("\nStopped watching.")
    finally:
        try:
            client.logout()
        except (RuntimeError, URLError) as exc:
            print(f"Could not revoke the watch-folder session: {exc}")


if __name__ == "__main__":
    main()
