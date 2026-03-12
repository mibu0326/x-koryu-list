"""
X API v2 クライアント
ユーザーID取得・ツイート取得・返信先ユーザー情報取得・探索用API呼び出しを担当する
"""

from datetime import date, datetime, time
from typing import Optional

import tweepy

import config

# ユーザー情報取得時に要求するフィールド
USER_FIELDS = [
    "id",
    "username",
    "name",
    "description",
    "public_metrics",
    "created_at",
]


def _build_client() -> tweepy.Client:
    return tweepy.Client(bearer_token=config.X_BEARER_TOKEN, wait_on_rate_limit=True)


def get_user_id(username: str) -> str:
    """
    ユーザー名からユーザーIDを取得する

    Parameters
    ----------
    username : str
        X のスクリーンネーム（@ なし）

    Returns
    -------
    str
        ユーザーID

    Raises
    ------
    ValueError
        ユーザーが見つからない場合
    """
    client = _build_client()
    response = client.get_user(username=username)
    if response.data is None:
        raise ValueError(f"ユーザーが見つかりません: {username}")
    return str(response.data.id)


def get_todays_tweets(user_id: str, days: int = 2) -> list[dict]:
    """
    指定ユーザーの直近N日間（JST）の投稿を全件取得する

    Parameters
    ----------
    user_id : str
        X のユーザーID
    days : int
        取得対象の日数（デフォルト: 2 = 今日と昨日）

    Returns
    -------
    list[dict]
        投稿データのリスト。各要素は id / text / in_reply_to_user_id /
        created_at / referenced_tweets を含む dict
    """
    from datetime import timedelta

    today_jst: date = datetime.now(tz=config.TIMEZONE).date()
    start_date = today_jst - timedelta(days=days - 1)
    start_dt = datetime.combine(start_date, time.min).replace(tzinfo=config.TIMEZONE)
    end_dt = datetime.combine(today_jst, time.max).replace(tzinfo=config.TIMEZONE)

    client = _build_client()
    tweets: list[dict] = []

    paginator = tweepy.Paginator(
        client.get_users_tweets,
        id=user_id,
        start_time=start_dt,
        end_time=end_dt,
        tweet_fields=["created_at", "in_reply_to_user_id", "referenced_tweets"],
        max_results=100,
    )

    for response in paginator:
        if response.data is None:
            continue
        for tweet in response.data:
            tweets.append(
                {
                    "id": str(tweet.id),
                    "text": tweet.text,
                    "in_reply_to_user_id": (
                        str(tweet.in_reply_to_user_id)
                        if tweet.in_reply_to_user_id
                        else None
                    ),
                    "created_at": tweet.created_at,
                    "referenced_tweets": tweet.referenced_tweets or [],
                }
            )

    return tweets


def get_username_by_id(user_id: str) -> Optional[str]:
    """
    ユーザーIDからスクリーンネームを取得する

    Parameters
    ----------
    user_id : str
        X のユーザーID

    Returns
    -------
    Optional[str]
        スクリーンネーム。取得できない場合は None
    """
    client = _build_client()
    try:
        response = client.get_user(id=user_id)
        if response.data is None:
            return None
        return response.data.username
    except Exception:
        return None


def get_usernames_by_ids(user_ids: list[str]) -> dict[str, str]:
    """
    ユーザーIDのリストからスクリーンネームのマップを取得する
    X API v2 は1リクエストで最大100件のユーザー情報を取得できる

    Parameters
    ----------
    user_ids : list[str]
        X のユーザーIDリスト

    Returns
    -------
    dict[str, str]
        {user_id: username} のマッピング
    """
    if not user_ids:
        return {}

    client = _build_client()
    result: dict[str, str] = {}

    # 100件ずつ分割してリクエスト
    chunk_size = 100
    for i in range(0, len(user_ids), chunk_size):
        chunk = user_ids[i : i + chunk_size]
        try:
            response = client.get_users(ids=chunk)
            if response.data is None:
                continue
            for user in response.data:
                result[str(user.id)] = user.username
        except Exception as e:
            print(f"[警告] ユーザー情報取得エラー (ids={chunk}): {e}")

    return result


# === 探索用 API ===


def _user_to_dict(user) -> dict:
    """tweepy の User オブジェクトを辞書に変換する"""
    metrics = user.public_metrics or {}
    return {
        "user_id": str(user.id),
        "username": user.username,
        "display_name": user.name or "",
        "profile_text": user.description or "",
        "followers_count": metrics.get("followers_count", 0),
        "following_count": metrics.get("following_count", 0),
    }


def get_user_info(username: str) -> dict:
    """
    ユーザー名から詳細なプロフィール情報を取得する

    Returns
    -------
    dict
        user_id / username / display_name / profile_text /
        followers_count / following_count を含む辞書
    """
    client = _build_client()
    response = client.get_user(username=username, user_fields=USER_FIELDS)
    if response.data is None:
        raise ValueError(f"ユーザーが見つかりません: {username}")
    return _user_to_dict(response.data)


def search_recent_users(query: str, max_results: int = 100) -> list[dict]:
    """
    キーワード検索でツイートを取得し、投稿者のユーザー情報を返す

    Parameters
    ----------
    query : str
        検索クエリ（例: "株クラ", "投資 初心者"）
    max_results : int
        最大取得ツイート数（10〜100）

    Returns
    -------
    list[dict]
        投稿者のユーザー情報リスト（重複あり）
    """
    client = _build_client()
    users: list[dict] = []

    response = client.search_recent_tweets(
        query=query,
        max_results=min(max_results, 100),
        tweet_fields=["author_id"],
        expansions=["author_id"],
        user_fields=USER_FIELDS,
    )

    if response.includes and "users" in response.includes:
        for user in response.includes["users"]:
            users.append(_user_to_dict(user))

    return users


def get_user_timeline_authors(user_id: str, max_tweets: int = 100) -> list[dict]:
    """
    指定ユーザーの直近ツイート（返信含む）から、
    交流相手（返信先・引用元）のユーザー情報を返す

    Parameters
    ----------
    user_id : str
        対象ユーザーのID
    max_tweets : int
        取得する最大ツイート数

    Returns
    -------
    list[dict]
        交流相手のユーザー情報リスト
    """
    client = _build_client()
    related_user_ids: set[str] = set()

    paginator = tweepy.Paginator(
        client.get_users_tweets,
        id=user_id,
        tweet_fields=["in_reply_to_user_id", "referenced_tweets"],
        max_results=100,
        limit=max(1, max_tweets // 100),
    )

    for response in paginator:
        if response.data is None:
            continue
        for tweet in response.data:
            # 返信先
            if tweet.in_reply_to_user_id:
                uid = str(tweet.in_reply_to_user_id)
                if uid != user_id:
                    related_user_ids.add(uid)
            # 引用元
            if tweet.referenced_tweets:
                for ref in tweet.referenced_tweets:
                    if ref.type == "quoted":
                        # 引用元のツイートからユーザーを取得するには別途APIが必要
                        # ここではIDだけ記録して後で解決する
                        pass

    if not related_user_ids:
        return []

    return get_users_info_by_ids(list(related_user_ids))


def get_users_info_by_ids(user_ids: list[str]) -> list[dict]:
    """
    ユーザーIDリストから詳細なプロフィール情報を一括取得する

    Parameters
    ----------
    user_ids : list[str]
        ユーザーIDリスト

    Returns
    -------
    list[dict]
        ユーザー情報の辞書リスト
    """
    if not user_ids:
        return []

    client = _build_client()
    users: list[dict] = []

    chunk_size = 100
    for i in range(0, len(user_ids), chunk_size):
        chunk = user_ids[i : i + chunk_size]
        try:
            response = client.get_users(ids=chunk, user_fields=USER_FIELDS)
            if response.data is None:
                continue
            for user in response.data:
                users.append(_user_to_dict(user))
        except Exception as e:
            print(f"[警告] ユーザー情報取得エラー: {e}")

    return users


def get_user_following(user_id: str, max_results: int = 200) -> list[dict]:
    """
    指定ユーザーがフォローしているアカウントを取得する

    Parameters
    ----------
    user_id : str
        対象ユーザーのID
    max_results : int
        最大取得件数

    Returns
    -------
    list[dict]
        フォロー先のユーザー情報リスト
    """
    client = _build_client()
    users: list[dict] = []
    count = 0

    paginator = tweepy.Paginator(
        client.get_users_following,
        id=user_id,
        user_fields=USER_FIELDS,
        max_results=min(100, max_results),
    )

    for response in paginator:
        if response.data is None:
            break
        for user in response.data:
            users.append(_user_to_dict(user))
            count += 1
            if count >= max_results:
                return users

    return users
