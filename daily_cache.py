"""
評価済みキャッシュ
一度リスト作成した候補を再評価しないためのキャッシュ機構
Google スプレッドシートに保存し、起点ユーザーごとにシートを分ける
"""

import gspread

import config

CACHE_SHEET_NAME = "_evaluated_cache"


def _get_creds():
    from sheets_writer import _build_creds
    return _build_creds()


def _get_or_create_cache_spreadsheet() -> gspread.Spreadsheet:
    """キャッシュ用スプレッドシートを取得（なければ作成）"""
    creds = _get_creds()
    gc = gspread.authorize(creds)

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

    file_metadata = {
        "name": CACHE_SHEET_NAME,
        "mimeType": "application/vnd.google-apps.spreadsheet",
        "parents": [parent_id],
    }
    created = drive.files().create(body=file_metadata, fields="id").execute()
    return gc.open_by_key(created["id"])


def _get_or_create_worksheet(spreadsheet: gspread.Spreadsheet, username: str) -> gspread.Worksheet:
    """起点ユーザーごとのワークシートを取得（なければ作成）"""
    sheet_name = f"@{username}"
    try:
        return spreadsheet.worksheet(sheet_name)
    except gspread.WorksheetNotFound:
        return spreadsheet.add_worksheet(title=sheet_name, rows=1000, cols=1)


def load_cache(username: str) -> set[str]:
    """指定ユーザーの評価済みユーザーIDセットを返す"""
    try:
        spreadsheet = _get_or_create_cache_spreadsheet()
        ws = _get_or_create_worksheet(spreadsheet, username)
        values = ws.get_all_values()

        user_ids = set()
        for row in values:
            if row and row[0]:
                user_ids.add(row[0])
        return user_ids
    except Exception:
        return set()


def save_cache(username: str, user_ids: set[str]) -> None:
    """指定ユーザーの評価済みIDをキャッシュに追記する"""
    try:
        existing = load_cache(username)
        new_ids = user_ids - existing

        if not new_ids:
            return

        spreadsheet = _get_or_create_cache_spreadsheet()
        ws = _get_or_create_worksheet(spreadsheet, username)

        rows = [[uid] for uid in sorted(new_ids)]
        next_row = len(existing) + 1
        ws.update(range_name=f"A{next_row}", values=rows)
    except Exception:
        pass
