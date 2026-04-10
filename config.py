"""
設定ファイル
APIキー、シートID、タイムゾーンなどの設定を管理する
ローカル（.env）でも Streamlit Cloud（st.secrets）でも動作する
"""

import os
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

load_dotenv()


def _get(key: str, default: str | None = None) -> str:
    """Streamlit Secrets → 環境変数 の順で取得する"""
    try:
        import streamlit as st
        if key in st.secrets:
            return str(st.secrets[key])
    except Exception:
        pass
    val = os.getenv(key, default)
    if val is None:
        raise KeyError(f"設定値が見つかりません: {key}")
    return val


# X (Twitter) API v2
X_BEARER_TOKEN: str = _get("X_BEARER_TOKEN")

# Google API
GOOGLE_DRIVE_FOLDER_ID: str = _get("GOOGLE_DRIVE_FOLDER_ID", "")
GOOGLE_SPREADSHEET_ID: str = _get("GOOGLE_SPREADSHEET_ID")
GOOGLE_SERVICE_ACCOUNT_FILE: str = _get("GOOGLE_SERVICE_ACCOUNT_FILE", "service_account.json")

# ローカル用: ファイルパス（旧OAuth用・コメントアウト保持）
GOOGLE_CREDENTIALS_FILE: str = _get("GOOGLE_CREDENTIALS_FILE", "credentials.json")
GOOGLE_TOKEN_FILE: str = _get("GOOGLE_TOKEN_FILE", "token.json")

# タイムゾーン
TIMEZONE = ZoneInfo("Asia/Tokyo")
