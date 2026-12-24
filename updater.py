"""Проверка, скачивание и автоматическая установка обновлений MiniCode через GitHub Releases."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

from PyQt6.QtCore import QThread, pyqtSignal

GITHUB_REPO = "danilneibet0-oss/MiniCode"
LATEST_RELEASE_API = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
RELEASES_PAGE_URL = f"https://github.com/{GITHUB_REPO}/releases/latest"
REQUEST_TIMEOUT_S = 10
DOWNLOAD_TIMEOUT_S = 30
DOWNLOAD_CHUNK_SIZE = 65536


def parse_version(version_str: str) -> tuple[int, ...]:
    """Преобразует строку версии вроде 'v1.2.3' или '1.2.0' в кортеж чисел."""
    cleaned = version_str.strip().lstrip("vV")
    nums = re.findall(r"\d+", cleaned)
    return tuple(int(n) for n in nums) if nums else (0,)


def is_newer_version(latest: str, current: str) -> bool:
    """Возвращает True, если latest строго новее current."""
    lv = parse_version(latest)
    cv = parse_version(current)
    max_len = max(len(lv), len(cv))
    lv += (0,) * (max_len - len(lv))
    cv += (0,) * (max_len - len(cv))
    return lv > cv


def _pick_installer_asset(assets: list[dict]) -> dict | None:
    """Выбирает установочный .exe файл из списка вложений релиза GitHub."""
    exe_assets = [
        a for a in assets
        if isinstance(a, dict)
        and str(a.get("name", "")).lower().endswith(".exe")
        and a.get("browser_download_url")
    ]
    if not exe_assets:
        return None
    for a in exe_assets:
        name = str(a.get("name", "")).lower()
        if "setup" in name:
            return a
    return exe_assets[0]


def fetch_latest_release(current_version: str) -> dict | None:
    """Запрашивает информацию о последнем релизе на GitHub.

    Возвращает словарь с полями:
      - version: str (tag_name без префикса 'v')
      - tag: str
      - url: str (html_url страницы релиза)
      - body: str (краткое описание релиза)
      - asset_url: str | None (прямая ссылка на установочник .exe)
      - asset_name: str | None
      - asset_size: int
    либо None, если новой версии нет.
    """
    req = urllib.request.Request(
        LATEST_RELEASE_API,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": f"MiniCode/{current_version}",
        },
    )
    last_exc: Exception | None = None
    data = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT_S) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            break
        except urllib.error.HTTPError:
            raise
        except Exception as exc:
            last_exc = exc
            if attempt < 2:
                time.sleep(0.8)
    if data is None:
        raise last_exc or RuntimeError("Не удалось подключиться к GitHub")

    tag = (data.get("tag_name") or "").strip()
    if not tag or not is_newer_version(tag, current_version):
        return None

    asset = _pick_installer_asset(data.get("assets") or [])
    return {
        "version": tag.lstrip("vV"),
        "tag": tag,
        "url": data.get("html_url") or RELEASES_PAGE_URL,
        "body": (data.get("body") or "").strip(),
        "asset_url": asset.get("browser_download_url") if asset else None,
        "asset_name": asset.get("name") if asset else None,
        "asset_size": int(asset.get("size") or 0) if asset else 0,
    }


def launch_installer_and_update(installer_path: str, install_dir: str | None = None) -> None:
    """Запускает скачанный установочник в тихом режиме и перезапускает MiniCode."""
    flags = ["/SILENT", "/NORESTART", "/SUPPRESSMSGBOXES", "/CLOSEAPPLICATIONS"]
    if install_dir:
        flags.append(f'/DIR="{install_dir}"')

    exe_after = os.path.join(install_dir, "MiniCode.exe") if install_dir else None

    if os.name == "nt" and exe_after and os.path.isfile(exe_after):
        # Пишем временный .bat-скрипт, чтобы избежать экранирования кавычек в cmd.exe /c
        bat_path = os.path.join(tempfile.gettempdir(), "minicode_apply_update.bat")
        flags_str = " ".join(flags)
        bat_content = (
            "@echo off\r\n"
            "chcp 65001 >nul\r\n"
            "ping 127.0.0.1 -n 3 >nul\r\n"
            f'"{installer_path}" {flags_str}\r\n'
            f'if exist "{exe_after}" start "" "{exe_after}"\r\n'
            'del "%~f0" >nul 2>&1\r\n'
        )
        with open(bat_path, "w", encoding="utf-8") as f:
            f.write(bat_content)

        creationflags = (
            getattr(subprocess, "DETACHED_PROCESS", 0)
            | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
            | getattr(subprocess, "CREATE_NO_WINDOW", 0)
        )
        subprocess.Popen(
            ["cmd.exe", "/c", bat_path],
            close_fds=True,
            creationflags=creationflags,
        )
    else:
        args = [installer_path, "/SILENT", "/NORESTART", "/SUPPRESSMSGBOXES", "/CLOSEAPPLICATIONS"]
        if install_dir:
            args.append(f"/DIR={install_dir}")
        subprocess.Popen(args, close_fds=True)


def get_current_install_dir() -> str | None:
    """Возвращает папку установленного MiniCode.exe, если запущено из сборки PyInstaller."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return None


class UpdateCheckThread(QThread):
    """Фоновый поток проверки обновлений, чтобы не блокировать запуск редактора."""

    update_available = pyqtSignal(dict)
    no_update = pyqtSignal()
    check_failed = pyqtSignal(str)

    def __init__(self, current_version: str, parent=None) -> None:
        super().__init__(parent)
        self.current_version = current_version

    def run(self) -> None:
        try:
            info = fetch_latest_release(self.current_version)
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                self.no_update.emit()
            else:
                self.check_failed.emit(f"HTTP {exc.code}: {exc.reason}")
        except Exception as exc:
            msg = str(exc)
            if "timed out" in msg.lower():
                msg = (
                    "Превышено время ожидания ответа от GitHub.\n"
                    "Проверьте подключение к интернету или VPN и попробуйте снова."
                )
            self.check_failed.emit(msg)
        else:
            if info:
                self.update_available.emit(info)
            else:
                self.no_update.emit()


class UpdateDownloadThread(QThread):
    """Фоновый поток скачивания установочника MiniCode_Setup.exe с прогрессом."""

    progress = pyqtSignal(int, int)  # (downloaded_bytes, total_bytes)
    download_finished = pyqtSignal(str)  # путь к скачанному .exe
    download_failed = pyqtSignal(str)

    def __init__(self, url: str, version: str, total_size: int = 0, parent=None) -> None:
        super().__init__(parent)
        self.url = url
        self.version = version
        self.total_size = total_size
        self._cancelled = False

    def cancel(self) -> None:
        self._cancelled = True

    def run(self) -> None:
        safe_ver = re.sub(r"[^0-9A-Za-z._-]", "_", self.version)
        target_path = os.path.join(tempfile.gettempdir(), f"MiniCode_Setup_{safe_ver}.exe")
        part_path = target_path + ".part"

        try:
            req = urllib.request.Request(
                self.url,
                headers={"User-Agent": f"MiniCode/{self.version}"},
            )
            with urllib.request.urlopen(req, timeout=DOWNLOAD_TIMEOUT_S) as resp:
                header_len = resp.headers.get("Content-Length")
                total = int(header_len) if header_len and header_len.isdigit() else self.total_size
                downloaded = 0

                with open(part_path, "wb") as f:
                    while not self._cancelled:
                        chunk = resp.read(DOWNLOAD_CHUNK_SIZE)
                        if not chunk:
                            break
                        f.write(chunk)
                        downloaded += len(chunk)
                        self.progress.emit(downloaded, total)

            if self._cancelled:
                self._remove_quiet(part_path)
                self.download_failed.emit("Загрузка отменена пользователем.")
                return

            if os.path.isfile(target_path):
                os.remove(target_path)
            os.replace(part_path, target_path)
            self.download_finished.emit(target_path)
        except Exception as exc:
            self._remove_quiet(part_path)
            self.download_failed.emit(str(exc))

    @staticmethod
    def _remove_quiet(path: str) -> None:
        try:
            if os.path.isfile(path):
                os.remove(path)
        except OSError:
            pass
