"""
候補収集エンジン
3つの探索入口を統合し、ループ構造で候補を収集・重複除外する
探索後にスクリーニング・スコアリングを行い、上位候補を返す
"""

from candidate import Candidate
from categories import INVESTMENT, Category
from follow_explorer import explore_by_following
from screener import get_following_ids, screen_candidates
from search_explorer import explore_by_search
from timeline_explorer import explore_by_timeline
from x_client import get_user_info


def collect_candidates(
    username: str,
    target_count: int = 100,
    max_loops: int = 3,
    category: Category = INVESTMENT,
    log=print,
) -> list[Candidate]:
    """
    3入口ループ探索 → スクリーニング → スコア順で候補を返す

    処理の流れ:
    1. 起点ユーザーのフォロー済み一覧を取得
    2. 検索から候補を集める
    3. 対象ユーザーのタイムラインから候補を集める
    4. 見つかった候補のフォロー欄からさらに探す
    5. スクリーニング（5条件で絞り込み）
    6. スコア降順でソート、上位を返す

    Parameters
    ----------
    username : str
        起点となるXアカウント名（@なし）
    target_count : int
        目標候補数（デフォルト: 100）
    max_loops : int
        フォロー欄探索の最大ループ回数
    log : callable
        進捗出力

    Returns
    -------
    list[Candidate]
        スクリーニング・スコアリング済みの候補リスト（スコア降順）
    """
    # 起点ユーザーの情報を取得
    log("起点ユーザーの情報を取得中...")
    origin_user = get_user_info(username)
    origin_id = origin_user["user_id"]

    # フォロー済みアカウントを先に取得（除外用）
    following_ids = get_following_ids(origin_id, log=log)

    # 重複管理: user_id → Candidate
    seen: dict[str, Candidate] = {}

    def _add_candidates(new_candidates: list[Candidate]) -> int:
        """候補を追加し、新規追加数を返す"""
        added = 0
        for c in new_candidates:
            if c.user_id == origin_id:
                continue
            if c.user_id not in seen:
                seen[c.user_id] = c
                added += 1
        return added

    # === Step 1: 検索から探す ===
    log("\n【検索から探す】")
    search_candidates = explore_by_search(category=category, log=log)
    added = _add_candidates(search_candidates)
    log(f"  検索合計: +{added} 件（累計: {len(seen)} 件）")

    # === Step 2: タイムラインから探す ===
    log("\n【タイムラインから探す】")
    timeline_candidates = explore_by_timeline(origin_id, username, log=log)
    added = _add_candidates(timeline_candidates)
    log(f"  タイムライン合計: +{added} 件（累計: {len(seen)} 件）")

    # === Step 3: フォロー欄から探す（ループ） ===
    log("\n【フォロー欄から探す】")
    follow_candidates = explore_by_following(origin_id, username, log=log)
    added = _add_candidates(follow_candidates)
    log(f"  フォロー欄合計: +{added} 件（累計: {len(seen)} 件）")

    candidates_to_expand = [
        c for c in follow_candidates if c.user_id in seen
    ]

    for loop_i in range(max_loops):
        if not candidates_to_expand:
            log("  → 掘り下げ対象がなくなりました")
            break

        log(f"\n  ループ {loop_i + 1}: {len(candidates_to_expand)} 件のフォロー欄を探索")

        next_expand: list[Candidate] = []
        prev_count = len(seen)

        for c in candidates_to_expand[:5]:
            sub_candidates = explore_by_following(
                c.user_id, c.username, max_results=100, log=log
            )
            new_added = _add_candidates(sub_candidates)
            if new_added > 0:
                next_expand.extend(
                    [sc for sc in sub_candidates if sc.user_id in seen]
                )

        loop_added = len(seen) - prev_count
        log(f"  ループ {loop_i + 1} 合計: +{loop_added} 件（累計: {len(seen)} 件）")

        if loop_added < 5:
            log("  → 探索効率が低下したためループ終了")
            break

        candidates_to_expand = next_expand

    # === Step 4: スクリーニング ===
    all_candidates = list(seen.values())
    screened = screen_candidates(
        all_candidates,
        origin_user_id=origin_id,
        following_ids=following_ids,
        category=category,
        log=log,
    )

    # === Step 5: スコア降順ソート ===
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
    return result
