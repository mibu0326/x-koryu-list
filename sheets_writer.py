"""
Google スプレッドシート出力モジュール
OAuth認証で自分のGoogleアカウントとして、共有フォルダ内にスプレッドシートを作成する
"""

import os
from datetime import datetime

import gspread
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build as build_service

import config

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",
]


def _build_creds() -> Credentials:
    """
    OAuth認証でCredentialsを取得する
    初回はブラウザが開いてログインを求められる
    2回目以降は token.json を使って自動認証する
    """
    creds = None

    if os.path.exists(config.GOOGLE_TOKEN_FILE):
        creds = Credentials.from_authorized_user_file(config.GOOGLE_TOKEN_FILE, SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(
                config.GOOGLE_CREDENTIALS_FILE, SCOPES
            )
            creds = flow.run_local_server(port=0)

        with open(config.GOOGLE_TOKEN_FILE, "w") as token:
            token.write(creds.to_json())

    return creds


def _get_or_create_subfolder(drive, username: str) -> str:
    """
    親フォルダの中にユーザー名のサブフォルダを取得または作成する
    """
    parent_id = config.GOOGLE_DRIVE_FOLDER_ID
    folder_name = f"@{username}"

    query = (
        f"name = '{folder_name}' "
        f"and '{parent_id}' in parents "
        f"and mimeType = 'application/vnd.google-apps.folder' "
        f"and trashed = false"
    )
    results = drive.files().list(q=query, fields="files(id)").execute()
    files = results.get("files", [])

    if files:
        return files[0]["id"]

    metadata = {
        "name": folder_name,
        "mimeType": "application/vnd.google-apps.folder",
        "parents": [parent_id],
    }
    folder = drive.files().create(body=metadata, fields="id").execute()
    print(f"フォルダ「{folder_name}」を作成しました。")
    return folder["id"]


def write_rows_to_sheet(rows: list[dict], username: str) -> str | None:
    """
    ユーザー名サブフォルダ内に新規スプレッドシートを作成し、行データを書き込む

    Parameters
    ----------
    rows : list[dict]
        [{"account_name": str, "url": str}, ...] のリスト
    username : str
        対象の X アカウント名（フォルダ名・シートタイトルに使用）

    Returns
    -------
    str | None
        作成したスプレッドシートの URL。rows が空の場合は None
    """
    if not rows:
        print("出力する行がありません。スプレッドシートへの書き込みをスキップします。")
        return None

    now = datetime.now(tz=config.TIMEZONE).strftime("%Y-%m-%d_%H%M")
    title = f"交流リスト_{now}"

    creds = _build_creds()
    drive = build_service("drive", "v3", credentials=creds)
    subfolder_id = _get_or_create_subfolder(drive, username)

    # Drive API でスプレッドシートをサブフォルダ内に作成
    file_metadata = {
        "name": title,
        "mimeType": "application/vnd.google-apps.spreadsheet",
        "parents": [subfolder_id],
    }
    created = drive.files().create(body=file_metadata, fields="id").execute()
    spreadsheet_id = created["id"]

    # gspread で書き込み
    gc = gspread.authorize(creds)
    spreadsheet = gc.open_by_key(spreadsheet_id)
    worksheet = spreadsheet.sheet1

    header = ["account_name", "url"]
    values = [header] + [[row["account_name"], row["url"]] for row in rows]
    worksheet.update(range_name="A1", values=values)

    url = f"https://docs.google.com/spreadsheets/d/{spreadsheet_id}"
    print(f"{len(rows)} 件をスプレッドシートに書き込みました。")
    print(f"スプレッドシートURL: {url}")
    return url
