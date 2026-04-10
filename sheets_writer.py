"""
Google スプレッドシート出力モジュール
サービスアカウント認証でスプレッドシートを作成・書き込みする
ローカル: service_account.json から認証
クラウド: Streamlit Secrets に保存したサービスアカウント情報から認証
"""

import os
from datetime import datetime, timedelta, timezone

import gspread
from google.oauth2.service_account import Credentials as SACredentials
from googleapiclient.discovery import build as build_service

import config

# 自動削除する日数（これより古いスプレッドシートを削除）
AUTO_DELETE_DAYS = 30

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",
]


def _build_creds():
    """
    サービスアカウント認証でCredentialsを取得する
    Streamlit Cloud: secrets の GOOGLE_SERVICE_ACCOUNT からJSON復元
    ローカル: service_account.json を使用
    """
    # Streamlit Cloud: secrets からサービスアカウント情報を取得
    try:
        import streamlit as st
        if "GOOGLE_SERVICE_ACCOUNT" in st.secrets:
            sa_info = dict(st.secrets["GOOGLE_SERVICE_ACCOUNT"])
            return SACredentials.from_service_account_info(sa_info, scopes=SCOPES)
    except Exception:
        pass

    # ローカル: service_account.json から取得
    sa_file = config.GOOGLE_SERVICE_ACCOUNT_FILE
    if os.path.exists(sa_file):
        return SACredentials.from_service_account_file(sa_file, scopes=SCOPES)

    # --- 以下は旧OAuth認証（フォールバック） ---
    # from google.auth.transport.requests import Request
    # from google.oauth2.credentials import Credentials as OAuthCredentials
    #
    # creds = None
    # is_cloud = False
    #
    # # Streamlit Cloud: secrets から個別キーでトークンを取得
    # try:
    #     import streamlit as st
    #     if "GOOGLE_REFRESH_TOKEN" in st.secrets:
    #         creds = OAuthCredentials(
    #             token=None,
    #             refresh_token=st.secrets["GOOGLE_REFRESH_TOKEN"],
    #             token_uri="https://oauth2.googleapis.com/token",
    #             client_id=st.secrets["GOOGLE_CLIENT_ID"],
    #             client_secret=st.secrets["GOOGLE_CLIENT_SECRET"],
    #             scopes=SCOPES,
    #         )
    #         is_cloud = True
    # except Exception:
    #     pass
    #
    # # ローカル: token.json から取得
    # if creds is None and os.path.exists(config.GOOGLE_TOKEN_FILE):
    #     creds = OAuthCredentials.from_authorized_user_file(config.GOOGLE_TOKEN_FILE, SCOPES)
    #
    # if creds is None:
    #     if os.path.exists(config.GOOGLE_CREDENTIALS_FILE):
    #         from google_auth_oauthlib.flow import InstalledAppFlow
    #         flow = InstalledAppFlow.from_client_secrets_file(
    #             config.GOOGLE_CREDENTIALS_FILE, SCOPES
    #         )
    #         creds = flow.run_local_server(port=0)
    #     else:
    #         raise RuntimeError("Google認証情報が見つかりません。")
    #
    # if not creds.valid and creds.refresh_token:
    #     creds.refresh(Request())
    #
    # if not is_cloud:
    #     with open(config.GOOGLE_TOKEN_FILE, "w") as token:
    #         token.write(creds.to_json())
    #
    # return creds

    raise RuntimeError(
        "Google認証情報が見つかりません。"
        f" service_account.json有={os.path.exists(sa_file)}"
    )


def _get_or_create_subfolder(drive, username: str) -> str:
    """
    親フォルダの中にユーザー名のサブフォルダを取得または作成する
    """
    parent_id = config.GOOGLE_DRIVE_FOLDER_ID
    folder_name = username if username.startswith("@") or username == "株クラ" else f"@{username}"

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


def _cleanup_old_files(drive, folder_id: str) -> None:
    """指定フォルダ内の古いスプレッドシートを自動削除する"""
    cutoff = datetime.now(timezone.utc) - timedelta(days=AUTO_DELETE_DAYS)
    cutoff_str = cutoff.strftime("%Y-%m-%dT%H:%M:%S")

    query = (
        f"'{folder_id}' in parents "
        f"and mimeType = 'application/vnd.google-apps.spreadsheet' "
        f"and createdTime < '{cutoff_str}' "
        f"and trashed = false"
    )
    resp = drive.files().list(q=query, fields="files(id, name)").execute()
    old_files = resp.get("files", [])

    for f in old_files:
        drive.files().delete(fileId=f["id"]).execute()
        print(f"  古いシートを削除: {f['name']}")

    if old_files:
        print(f"  {len(old_files)} 件の古いシートを削除しました。")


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

    # gspread でスプレッドシートを作成し、共有フォルダに移動
    gc = gspread.authorize(creds)
    spreadsheet = gc.create(title, folder_id=subfolder_id)
    spreadsheet_id = spreadsheet.id
    worksheet = spreadsheet.sheet1

    header = ["account_name", "url", "score", "source_type", "discovered_from", "reason"]
    values = [header] + [
        [
            row.get("account_name", ""),
            row.get("url", ""),
            row.get("score", 0),
            row.get("source_type", ""),
            row.get("discovered_from", ""),
            row.get("reason", ""),
        ]
        for row in rows
    ]
    worksheet.update(range_name="A1", values=values)

    url = f"https://docs.google.com/spreadsheets/d/{spreadsheet_id}"
    print(f"{len(rows)} 件をスプレッドシートに書き込みました。")
    print(f"スプレッドシートURL: {url}")

    # 古いスプレッドシートを自動削除
    try:
        _cleanup_old_files(drive, subfolder_id)
    except Exception as e:
        print(f"  古いシートの削除中にエラー（無視します）: {e}")

    return url
