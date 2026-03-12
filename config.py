"""
設定ファイル
APIキー、シートID、タイムゾーンなどの設定を管理する
"""

import os
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

load_dotenv()

# X (Twitter) API v2
X_BEARER_TOKEN: str = os.environ["X_BEARER_TOKEN"]

# Google API (OAuth)
GOOGLE_CREDENTIALS_FILE: str = os.getenv("GOOGLE_CREDENTIALS_FILE", "credentials.json")
GOOGLE_TOKEN_FILE: str = os.getenv("GOOGLE_TOKEN_FILE", "token.json")
GOOGLE_DRIVE_FOLDER_ID: str = os.environ["GOOGLE_DRIVE_FOLDER_ID"]

# タイムゾーン
TIMEZONE = ZoneInfo("Asia/Tokyo")
