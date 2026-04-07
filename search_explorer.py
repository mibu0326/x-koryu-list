"""
検索起点の候補探索
カテゴリ別キーワードで検索し、候補アカウントを発見する
"""

from candidate import Candidate
from categories import Category
from x_client import search_recent_users


def explore_by_search(category: Category, max_per_query: int = 50, log=print) -> list[Candidate]:
    """
    投資系キーワードで検索し、候補を収集する

    Parameters
    ----------
    max_per_query : int
        1クエリあたりの最大取得ツイート数
    log : callable
        進捗出力

    Returns
    -------
    list[Candidate]
        発見した候補リスト（重複あり）
    """
    candidates: list[Candidate] = []

    for query in category.search_queries:
        log(f"  検索: 「{query}」")
        try:
            users = search_recent_users(query, max_results=max_per_query)
            for user_data in users:
                candidates.append(
                    Candidate(
                        user_id=user_data["user_id"],
                        username=user_data["username"],
                        display_name=user_data["display_name"],
                        profile_text=user_data["profile_text"],
                        followers_count=user_data["followers_count"],
                        following_count=user_data["following_count"],
                        is_blue=user_data.get("is_blue", False),
                        source_type="search",
                        discovered_from=f"検索: {query}",
                        layer=0,
                    )
                )
            log(f"    → {len(users)} 件のアカウントを発見")
        except Exception as e:
            log(f"    → エラー: {e}")

    return candidates
