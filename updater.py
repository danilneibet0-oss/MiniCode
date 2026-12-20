"""Проверка обновлений MiniCode через GitHub Releases API (без скачивания файлов)."""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.request

from PyQt6.QtCore import QThread, pyqtSignal

GITHUB_REPO = "danilneibet0-oss/MiniCode"
LATEST_RELEASE_API = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
RELEASES_PAGE_URL = f"https://github.com/{GITHUB_REPO}/releases/latest"
REQUEST_TIMEOUT_S = 5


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


def fetch_latest_release(current_version: str) -> dict | None:
    """Запрашивает информацию о последнем релизе на GitHub.

    Возвращает словарь с полями:
      - version: str (tag_name без префикса 'v')
      - url: str (html_url страницы релиза)
      - body: str (краткое описание релиза)
    либо None, если новой версии нет.
    При сетевой ошибке выбрасывает исключение (вызывающий код решает, молчать ли).
    """
    req = urllib.request.Request(
        LATEST_RELEASE_API,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": f"MiniCode/{current_version}",
        },
    )
    with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT_S) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    tag = (data.get("tag_name") or "").strip()
    if not tag:
        return None
    if not is_newer_version(tag, current_version):
        return None

    return {
        "version": tag.lstrip("vV"),
        "tag": tag,
        "url": data.get("html_url") or RELEASES_PAGE_URL,
        "body": (data.get("body") or "").strip(),
    }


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
            # 404 означает, что релизы ещё не опубликованы
            if exc.code == 404:
                self.no_update.emit()
            else:
                self.check_failed.emit(f"HTTP {exc.code}: {exc.reason}")
        except Exception as exc:
            self.check_failed.emit(str(exc))
        else:
            if info:
                self.update_available.emit(info)
            else:
                self.no_update.emit()
