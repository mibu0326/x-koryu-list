"""
X API v2 クライアント
探索・スクリーニング用のAPI呼び出しを担当する
"""

import tweepy

from api_counter import counter
import config

# ユーザー情報取得時に要求するフィールド
USER_FIELDS = [
    "id",
    "username",
    "name",
    "description",
    "public_metrics",
    "created_at",
    "verified_type",
]


def _build_client() -> tweepy.Client:
    return tweepy.Client(bearer_token=config.X_BEARER_TOKEN, wait_on_rate_limit=True)


# === 探索用 API ===


def _user_to_dict(user) -> dict:
    """tweepy の User オブジェクトを辞書に変換する"""
    metrics = user.public_metrics or {}
    # ブルーバッジ判定: verified_type が "blue" または X Premium 課金ユーザー
    is_blue = getattr(user, "verified_type", None) == "blue"
    return {
        "user_id": str(user.id),
        "username": user.username,
        "display_name": user.name or "",
        "profile_text": user.description or "",
        "followers_count": metrics.get("followers_count", 0),
        "following_count": metrics.get("following_count", 0),
        "is_blue": is_blue,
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
    counter.add_call()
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
    tweet_count = len(response.data) if response.data else 0
    counter.add_call(tweet_count)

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
        tweet_count = len(response.data) if response.data else 0
        counter.add_call(tweet_count)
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
            counter.add_call()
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
        counter.add_call()
        if response.data is None:
            break
        for user in response.data:
            users.append(_user_to_dict(user))
            count += 1
            if count >= max_results:
                return users

    return users
