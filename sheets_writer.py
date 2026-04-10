"""
Google スプレッドシート出力モジュール
固定のスプレッドシートに日付ごとのシートタブを追加して書き込む
サービスアカウントは編集者として書き込むだけなので、Drive容量を消費しない
"""

import os
from datetime import datetime

import gspread
from google.oauth2.service_account import Credentials as SACredentials

import config

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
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

    raise RuntimeError(
        "Google認証情報が見つかりません。"
        f" service_account.json有={os.path.exists(sa_file)}"
    )


def write_rows_to_sheet(rows: list[dict], username: str) -> str | None:
    """
    固定スプレッドシートに日付タブを追加してデータを書き込む

    Parameters
    ----------
    rows : list[dict]
        [{"account_name": str, "url": str, ...}] のリスト
    username : str
        シートタブ名に使用

    Returns
    -------
    str | None
        スプレッドシートの URL。rows が空の場合は None
    """
    if not rows:
        print("出力する行がありません。スプレッドシートへの書き込みをスキップします。")
        return None

    now = datetime.now(tz=config.TIMEZONE)
    tab_name = f"{now.strftime('%Y-%m-%d_%H%M')}_{username}"

    creds = _build_creds()
    gc = gspread.authorize(creds)
    spreadsheet = gc.open_by_key(config.GOOGLE_SPREADSHEET_ID)

    # 新しいシートタブを先頭に追加
    worksheet = spreadsheet.add_worksheet(title=tab_name, rows=len(rows) + 1, cols=6, index=0)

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

    spreadsheet_id = config.GOOGLE_SPREADSHEET_ID
    url = f"https://docs.google.com/spreadsheets/d/{spreadsheet_id}#gid={worksheet.id}"
    print(f"{len(rows)} 件をシートタブ「{tab_name}」に書き込みました。")
    print(f"スプレッドシートURL: {url}")
    return url
