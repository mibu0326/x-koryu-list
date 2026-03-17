"""
候補収集エンジン
「浅く広く取って、深掘りは上位だけ」の設計

探索: 検索 → フォロー欄探索（条件一致アカウントのフォロー欄30件ずつ再帰）
※タイムライン探索は費用対効果が低いため停止
スクリーニング: 一次（API不要）→ 二次（上位のみ投稿確認）
当日キャッシュ: 同日中の再評価を防止
"""

from candidate import Candidate
from categories import INVESTMENT, Category
from daily_cache import load_cache, save_cache
from follow_explorer import explore_by_following
from screener import (
    check_category_profile,
    check_follower_balance,
    check_follower_limits,
    check_profile_exclusion,
    get_following_ids,
    screen_candidates,
)
from search_explorer import explore_by_search
from x_client import get_user_info


def _passes_primary_screen(c: Candidate, category: Category) -> bool:
    """一次判定を通過するかチェック（フォロー欄再帰展開用）"""
    if not check_category_profile(c, category):
        return False
    if check_profile_exclusion(c, category) is not None:
        return False
    if check_follower_limits(c, category) is not None:
        return False
    if not check_follower_balance(c):
        return False
    return True


def collect_candidates(
    username: str,
    target_count: int = 100,
    max_follow_depth: int = 2,
    category: Category = INVESTMENT,
    log=print,
) -> list[Candidate]:
    """
    探索 → 一次判定 → 二次判定（上位のみ）→ スコア順で候補を返す
    """
    # 起点ユーザーの情報を取得
    log("起点ユーザーの情報を取得中...")
    origin_user = get_user_info(username)
    origin_id = origin_user["user_id"]

    # フォロー済みアカウントを先に取得（除外用）
    following_ids = get_following_ids(origin_id, log=log)

    # 評価済みキャッシュを読み込み（起点ユーザーごと）
    cached_ids = load_cache(username)
    if cached_ids:
        log(f"キャッシュ: {len(cached_ids)} 件の評価済みアカウントをスキップ")

    # 重複管理
    seen: dict[str, Candidate] = {}

    def _add_candidates(new_candidates: list[Candidate]) -> int:
        added = 0
        for c in new_candidates:
            if c.user_id == origin_id:
                continue
            if c.user_id in cached_ids:
                continue
            if c.user_id in following_ids:
                continue
            if c.user_id not in seen:
                seen[c.user_id] = c
                added += 1
        return added

    # === Step 1: 検索から探す ===
    log("\n【検索から探す】")
    search_candidates = explore_by_search(category=category, max_per_query=50, log=log)
    added = _add_candidates(search_candidates)
    log(f"  検索合計: +{added} 件（累計: {len(seen)} 件）")

    # === Step 2: フォロー欄から探す（条件一致アカウントを再帰的に展開） ===
    log("\n【フォロー欄から探す】")

    # まず起点ユーザーのフォロー欄
    follow_candidates = explore_by_following(origin_id, username, max_results=100, log=log)
    added = _add_candidates(follow_candidates)
    log(f"  フォロー欄合計: +{added} 件（累計: {len(seen)} 件）")

    # 一次判定を通過したアカウントのフォロー欄を再帰的に探索
    # 各アカウントのフォロー欄30件ずつ確認
    expand_queue: list[Candidate] = [
        c for c in follow_candidates
        if c.user_id in seen and _passes_primary_screen(c, category)
    ]

    for depth in range(max_follow_depth):
        if not expand_queue:
            break

        expand_targets = expand_queue[:5]
        log(f"\n  深掘り{depth + 1}: {len(expand_targets)}件のフォロー欄を探索（各30件）")
        prev_count = len(seen)
        next_queue: list[Candidate] = []

        for c in expand_targets:
            sub_candidates = explore_by_following(
                c.user_id, c.username, max_results=30, log=log
            )
            new_added = _add_candidates(sub_candidates)
            if new_added > 0:
                # 新規追加分で一次判定通過するものを次の展開対象に
                for sc in sub_candidates:
                    if sc.user_id in seen and _passes_primary_screen(sc, category):
                        next_queue.append(sc)

        depth_added = len(seen) - prev_count
        log(f"  深掘り{depth + 1} 合計: +{depth_added} 件（累計: {len(seen)} 件）")

        if depth_added < 3:
            log("  → 探索効率が低下したため終了")
            break

        expand_queue = next_queue

    # === Step 3: スクリーニング（二段階） ===
    all_candidates = list(seen.values())
    # 少数取得時は全件二次判定、大量取得時は上位30件に限定
    deep_check_limit = target_count if target_count <= 30 else min(target_count // 3, 30)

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

    result = screened[:target_count]
    log(f"\n最終結果: {len(result)} 件（スコア順）")

    # キャッシュ保存（起点ユーザーごと）
    evaluated_ids = {c.user_id for c in all_candidates}
    save_cache(username, evaluated_ids)

    return result
