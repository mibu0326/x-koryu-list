"""
返信先ユーザー抽出モジュール
当日の投稿から返信先ユーザーIDを抽出し、重複除外する
"""


def extract_reply_targets(tweets: list[dict]) -> list[str]:
    """
    ツイートリストから返信先ユーザーIDを抽出する

    返信投稿の条件: in_reply_to_user_id が存在すること
    引用・メンション・いいねは対象外

    Parameters
    ----------
    tweets : list[dict]
        x_client.get_todays_tweets() が返すツイートデータのリスト

    Returns
    -------
    list[str]
        返信先ユーザーIDのリスト（重複あり）
    """
    user_ids: list[str] = []
    for tweet in tweets:
        reply_to = tweet.get("in_reply_to_user_id")
        if reply_to:
            user_ids.append(reply_to)
    return user_ids


def deduplicate_users(user_ids: list[str]) -> list[str]:
    """
    ユーザーIDリストから重複を除外する（順序保持）

    Parameters
    ----------
    user_ids : list[str]
        ユーザーIDのリスト（重複あり）

    Returns
    -------
    list[str]
        重複除外済みユーザーIDのリスト
    """
    seen: set[str] = set()
    unique: list[str] = []
    for uid in user_ids:
        if uid not in seen:
            seen.add(uid)
            unique.append(uid)
    return unique


def build_user_rows(user_id_to_username: dict[str, str]) -> list[dict]:
    """
    {user_id: username} のマッピングから出力行を生成する

    Parameters
    ----------
    user_id_to_username : dict[str, str]
        ユーザーID → スクリーンネームのマッピング

    Returns
    -------
    list[dict]
        [{"account_name": str, "url": str}, ...] のリスト
    """
    rows: list[dict] = []
    for username in user_id_to_username.values():
        rows.append(
            {
                "account_name": username,
                "url": f"https://x.com/{username}",
            }
        )
    return rows
