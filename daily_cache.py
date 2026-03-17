"""
評価済みキャッシュ
一度リスト作成した候補を再評価しないためのキャッシュ機構
Google スプレッドシートに保存し、Streamlit Cloud でも永続化する
"""

import gspread

import config

# キャッシュ用スプレッドシート名（Google Drive の親フォルダ内に自動作成）
CACHE_SHEET_NAME = "_evaluated_cache"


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
    """過去に評価済みのユーザーIDセットを返す"""
    try:
        spreadsheet = _get_or_create_cache_sheet()
        ws = spreadsheet.sheet1
        values = ws.get_all_values()

        if not values:
            return set()

        user_ids = set()
        for row in values:
            if row and row[0]:
                user_ids.add(row[0])

        return user_ids
    except Exception:
        return set()


def save_cache(user_ids: set[str]) -> None:
    """評価済みユーザーIDをキャッシュに追記する"""
    try:
        existing = load_cache()
        new_ids = user_ids - existing

        if not new_ids:
            return

        spreadsheet = _get_or_create_cache_sheet()
        ws = spreadsheet.sheet1

        rows = [[uid] for uid in sorted(new_ids)]
        next_row = len(existing) + 1
        ws.update(range_name=f"A{next_row}", values=rows)
    except Exception:
        pass  # キャッシュ保存失敗は無視（次回再評価されるだけ）
