"""
タイムライン起点の候補探索
指定アカウントの交流相手から候補を発見する
"""

from candidate import Candidate
from x_client import get_user_timeline_authors


def explore_by_timeline(
    user_id: str, username: str, max_tweets: int = 100, log=print
) -> list[Candidate]:
    """
    対象ユーザーのタイムライン（返信・引用）から交流相手を収集する

    Parameters
    ----------
    user_id : str
        対象ユーザーのID
    username : str
        対象ユーザーのスクリーンネーム（ログ用）
    max_tweets : int
        取得する最大ツイート数
    log : callable
        進捗出力

    Returns
    -------
    list[Candidate]
        発見した候補リスト
    """
    log(f"  @{username} のタイムラインから交流相手を探索中...")

    try:
        users = get_user_timeline_authors(user_id, max_tweets=max_tweets)
        candidates = [
            Candidate(
                user_id=u["user_id"],
                username=u["username"],
                display_name=u["display_name"],
                profile_text=u["profile_text"],
                followers_count=u["followers_count"],
                following_count=u["following_count"],
                source_type="timeline",
                discovered_from=f"@{username} のタイムライン",
            )
            for u in users
        ]
        log(f"    → {len(candidates)} 件のアカウントを発見")
        return candidates
    except Exception as e:
        log(f"    → エラー: {e}")
        return []
