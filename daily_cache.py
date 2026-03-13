"""
当日キャッシュ
同じ候補を同日中に再評価しないためのキャッシュ機構
"""

import json
import os
from datetime import datetime

from config import TIMEZONE

CACHE_FILE = "daily_cache.json"


def _today_str() -> str:
    return datetime.now(tz=TIMEZONE).strftime("%Y-%m-%d")


def load_cache() -> set[str]:
    """当日すでに評価済みのユーザーIDセットを返す"""
    if not os.path.exists(CACHE_FILE):
        return set()

    try:
        with open(CACHE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (json.JSONDecodeError, OSError):
        return set()

    if data.get("date") != _today_str():
        return set()

    return set(data.get("user_ids", []))


def save_cache(user_ids: set[str]) -> None:
    """評価済みユーザーIDをキャッシュに保存する"""
    existing = load_cache()
    merged = existing | user_ids

    data = {
        "date": _today_str(),
        "user_ids": list(merged),
    }
    with open(CACHE_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
