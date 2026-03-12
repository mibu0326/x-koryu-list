"""
候補収集エンジン
3つの探索入口を統合し、ループ構造で候補を収集・重複除外する
"""

from candidate import Candidate
from follow_explorer import explore_by_following
from search_explorer import explore_by_search
from timeline_explorer import explore_by_timeline
from x_client import get_user_info


def collect_candidates(
    username: str,
    target_count: int = 100,
    max_loops: int = 3,
    log=print,
) -> list[Candidate]:
    """
    3入口ループ探索で候補を収集する

    処理の流れ:
    1. 検索から候補を集める
    2. 対象ユーザーのタイムラインから候補を集める
    3. 見つかった候補のフォロー欄からさらに探す
    4. 目標件数に達するか、探索効率が下がるまで繰り返す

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
        重複除外済みの候補リスト
    """
    # 起点ユーザーの情報を取得
    log("起点ユーザーの情報を取得中...")
    origin_user = get_user_info(username)
    origin_id = origin_user["user_id"]

    # 重複管理: user_id → Candidate
    seen: dict[str, Candidate] = {}

    def _add_candidates(new_candidates: list[Candidate]) -> int:
        """候補を追加し、新規追加数を返す"""
        added = 0
        for c in new_candidates:
            # 起点ユーザー自身は除外
            if c.user_id == origin_id:
                continue
            if c.user_id not in seen:
                seen[c.user_id] = c
                added += 1
        return added

    # === Step 1: 検索から探す ===
    log("\n【検索から探す】")
    search_candidates = explore_by_search(log=log)
    added = _add_candidates(search_candidates)
    log(f"  検索合計: +{added} 件（累計: {len(seen)} 件）")

    if len(seen) >= target_count:
        return _finalize(seen, target_count)

    # === Step 2: タイムラインから探す ===
    log("\n【タイムラインから探す】")
    timeline_candidates = explore_by_timeline(origin_id, username, log=log)
    added = _add_candidates(timeline_candidates)
    log(f"  タイムライン合計: +{added} 件（累計: {len(seen)} 件）")

    if len(seen) >= target_count:
        return _finalize(seen, target_count)

    # === Step 3: フォロー欄から探す（ループ） ===
    log("\n【フォロー欄から探す】")

    # まず起点ユーザーのフォロー欄
    follow_candidates = explore_by_following(origin_id, username, log=log)
    added = _add_candidates(follow_candidates)
    log(f"  フォロー欄合計: +{added} 件（累計: {len(seen)} 件）")

    # 発見済み候補のフォロー欄を掘り下げる（ループ）
    # 新しく見つかった候補の中からフォロー欄を探索する
    candidates_to_expand = [
        c for c in follow_candidates if c.user_id in seen
    ]

    for loop_i in range(max_loops):
        if len(seen) >= target_count:
            break
        if not candidates_to_expand:
            log("  → 掘り下げ対象がなくなりました")
            break

        log(f"\n  ループ {loop_i + 1}: {len(candidates_to_expand)} 件のフォロー欄を探索")

        next_expand: list[Candidate] = []
        prev_count = len(seen)

        # 最大5件のアカウントのフォロー欄を掘る
        for c in candidates_to_expand[:5]:
            if len(seen) >= target_count:
                break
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

        # 新規が少ない場合は効率が下がっているので終了
        if loop_added < 5:
            log("  → 探索効率が低下したためループ終了")
            break

        candidates_to_expand = next_expand

    return _finalize(seen, target_count)


def _finalize(seen: dict[str, Candidate], target_count: int) -> list[Candidate]:
    """候補リストを確定する（上限件数で切る）"""
    candidates = list(seen.values())
    if len(candidates) > target_count:
        candidates = candidates[:target_count]
    return candidates
