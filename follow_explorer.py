"""
フォロー欄起点の候補探索
条件に合いそうなアカウントのフォロー欄から類似候補を追加発見する
"""

from candidate import Candidate
from x_client import get_user_following


def explore_by_following(
    user_id: str,
    username: str,
    max_results: int = 200,
    log=print,
) -> list[Candidate]:
    """
    指定ユーザーのフォロー欄から候補を収集する

    Parameters
    ----------
    user_id : str
        起点となるユーザーのID
    username : str
        起点ユーザーのスクリーンネーム（ログ用）
    max_results : int
        最大取得件数
    log : callable
        進捗出力

    Returns
    -------
    list[Candidate]
        発見した候補リスト
    """
    log(f"  @{username} のフォロー欄を探索中...")

    try:
        users = get_user_following(user_id, max_results=max_results)
        candidates = [
            Candidate(
                user_id=u["user_id"],
                username=u["username"],
                display_name=u["display_name"],
                profile_text=u["profile_text"],
                followers_count=u["followers_count"],
                following_count=u["following_count"],
                is_blue=u.get("is_blue", False),
                source_type="follow",
                discovered_from=f"@{username} のフォロー欄",
            )
            for u in users
        ]
        log(f"    → {len(candidates)} 件のアカウントを発見")
        return candidates
    except Exception as e:
        log(f"    → エラー: {e}")
        return []
