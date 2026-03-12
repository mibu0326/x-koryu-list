"""
X API v2 クライアント
ユーザーID取得・ツイート取得・返信先ユーザー情報取得を担当する
"""

from datetime import date, datetime, time
from typing import Optional

import tweepy

import config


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
