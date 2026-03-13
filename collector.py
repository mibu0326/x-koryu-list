"""
候補収集エンジン
「浅く広く取って、深掘りは上位だけ」の設計

探索: 検索（4本）+ フォロー欄（ループ1回・展開2件）
※タイムライン探索は費用対効果が低いため一旦停止
スクリーニング: 一次（API不要）→ 二次（上位50件のみ5投稿で判定）
当日キャッシュ: 同日中の再評価を防止
"""

from candidate import Candidate
from categories import INVESTMENT, Category
from daily_cache import load_cache, save_cache
from follow_explorer import explore_by_following
from screener import get_following_ids, screen_candidates
from search_explorer import explore_by_search
from x_client import get_user_info


def collect_candidates(
    username: str,
    target_count: int = 100,
    max_loops: int = 1,
    category: Category = INVESTMENT,
    log=print,
) -> list[Candidate]:
    """
    探索 → 一次判定 → 二次判定（上位のみ）→ スコア順で候補を返す

    Parameters
    ----------
    username : str
        起点となるXアカウント名（@なし）
    target_count : int
        目標候補数（デフォルト: 100）
    max_loops : int
        フォロー欄探索の最大ループ回数（デフォルト: 1）
    log : callable
        進捗出力
    """
    # 起点ユーザーの情報を取得
    log("起点ユーザーの情報を取得中...")
    origin_user = get_user_info(username)
    origin_id = origin_user["user_id"]

    # フォロー済みアカウントを先に取得（除外用）
    following_ids = get_following_ids(origin_id, log=log)

    # 当日キャッシュを読み込み（同日中の再評価を防止）
    cached_ids = load_cache()
    if cached_ids:
        log(f"当日キャッシュ: {len(cached_ids)} 件の評価済みアカウントをスキップ")

    # 重複管理: user_id → Candidate
    seen: dict[str, Candidate] = {}

    def _add_candidates(new_candidates: list[Candidate]) -> int:
        """候補を追加し、新規追加数を返す"""
        added = 0
        for c in new_candidates:
            if c.user_id == origin_id:
                continue
            if c.user_id in cached_ids:
                continue
            if c.user_id not in seen:
                seen[c.user_id] = c
                added += 1
        return added

    # === Step 1: 検索から探す ===
    log("\n【検索から探す】")
    search_candidates = explore_by_search(category=category, max_per_query=30, log=log)
    added = _add_candidates(search_candidates)
    log(f"  検索合計: +{added} 件（累計: {len(seen)} 件）")

    # === Step 2: フォロー欄から探す ===
    log("\n【フォロー欄から探す】")
    follow_candidates = explore_by_following(origin_id, username, max_results=100, log=log)
    added = _add_candidates(follow_candidates)
    log(f"  フォロー欄合計: +{added} 件（累計: {len(seen)} 件）")

    # フォロー欄の深掘り（上位2件のみ、1ループのみ）
    candidates_to_expand = [
        c for c in follow_candidates if c.user_id in seen
    ]

    for loop_i in range(max_loops):
        if not candidates_to_expand:
            break

        log(f"\n  ループ {loop_i + 1}: 上位2件のフォロー欄を探索")
        prev_count = len(seen)

        for c in candidates_to_expand[:2]:
            sub_candidates = explore_by_following(
                c.user_id, c.username, max_results=50, log=log
            )
            _add_candidates(sub_candidates)

        loop_added = len(seen) - prev_count
        log(f"  ループ {loop_i + 1} 合計: +{loop_added} 件（累計: {len(seen)} 件）")

    # === Step 3: スクリーニング（二段階） ===
    all_candidates = list(seen.values())

    # 二次判定の対象数 = 目標の半分（上位だけ深掘り）
    deep_check_limit = min(target_count // 2, 50)

    screened = screen_candidates(
        all_candidates,
        origin_user_id=origin_id,
        following_ids=following_ids,
        category=category,
        deep_check_limit=deep_check_limit,
        log=log,
    )

    # === Step 4: スコア降順ソート ===
    screened.sort(key=lambda c: c.score, reverse=True)

    # 選定理由を生成
    for c in screened:
        reasons = []
        if c.matched_conditions:
            reasons.extend(c.matched_conditions)
        if c.post_check_result and c.post_check_result not in ("取得スキップ", "普通"):
            reasons.append(c.post_check_result)
        if c.reply_check_result and c.reply_check_result not in ("取得スキップ",):
            reasons.append(c.reply_check_result)
        c.reason = " / ".join(reasons) if reasons else "基本条件適合"

    # 上位 target_count 件を返す
    result = screened[:target_count]
    log(f"\n最終結果: {len(result)} 件（スコア順）")

    # キャッシュに評価済みIDを保存
    evaluated_ids = {c.user_id for c in all_candidates}
    save_cache(evaluated_ids)

    return result
