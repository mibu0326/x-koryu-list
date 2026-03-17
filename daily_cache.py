"""
当日キャッシュ
同じ候補を同日中に再評価しないためのキャッシュ機構
Google スプレッドシートに保存し、Streamlit Cloud でも永続化する
"""

from datetime import datetime

import gspread

import config

# キャッシュ用スプレッドシート名（Google Drive の親フォルダ内に自動作成）
CACHE_SHEET_NAME = "_daily_cache"


def _today_str() -> str:
    return datetime.now(tz=config.TIMEZONE).strftime("%Y-%m-%d")


def _get_creds():
    """sheets_writer と同じ認証を使う"""
    from sheets_writer import _build_creds
    return _build_creds()


def _get_or_create_cache_sheet() -> gspread.Spreadsheet:
    """キャッシュ用スプレッドシートを取得（なければ作成）"""
    creds = _get_creds()
    gc = gspread.authorize(creds)

    # 既存のキャッシュシートを検索
    try:
        from googleapiclient.discovery import build as build_service
        drive = build_service("drive", "v3", credentials=creds)
        parent_id = config.GOOGLE_DRIVE_FOLDER_ID

        query = (
            f"name = '{CACHE_SHEET_NAME}' "
            f"and '{parent_id}' in parents "
            f"and mimeType = 'application/vnd.google-apps.spreadsheet' "
            f"and trashed = false"
        )
        results = drive.files().list(q=query, fields="files(id)").execute()
        files = results.get("files", [])

        if files:
            return gc.open_by_key(files[0]["id"])

        # なければ作成
        file_metadata = {
            "name": CACHE_SHEET_NAME,
            "mimeType": "application/vnd.google-apps.spreadsheet",
            "parents": [parent_id],
        }
        created = drive.files().create(body=file_metadata, fields="id").execute()
        return gc.open_by_key(created["id"])
    except Exception:
        raise


def load_cache() -> set[str]:
    """当日すでに評価済みのユーザーIDセットを返す"""
    try:
        spreadsheet = _get_or_create_cache_sheet()
        ws = spreadsheet.sheet1
        values = ws.get_all_values()

        if not values:
            return set()

        # 1行目: ["date", "2026-03-17"]
        if len(values[0]) >= 2 and values[0][0] == "date":
            cached_date = values[0][1]
            if cached_date != _today_str():
                return set()
        else:
            return set()

        # 2行目以降: ユーザーID
        user_ids = set()
        for row in values[1:]:
            if row and row[0]:
                user_ids.add(row[0])

        return user_ids
    except Exception:
        return set()


def save_cache(user_ids: set[str]) -> None:
    """評価済みユーザーIDをキャッシュに保存する"""
    try:
        existing = load_cache()
        merged = existing | user_ids

        spreadsheet = _get_or_create_cache_sheet()
        ws = spreadsheet.sheet1
        ws.clear()

        rows = [["date", _today_str()]]
        for uid in sorted(merged):
            rows.append([uid])

        ws.update(range_name="A1", values=rows)
    except Exception:
        pass  # キャッシュ保存失敗は無視（次回再評価されるだけ）
