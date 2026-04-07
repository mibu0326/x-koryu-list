"""
候補収集エンジン（v3 Layer構造対応）

探索はLayer構造で行う:
  Layer0: 検索「株クラ」から取得した初期20アカウント
  Layer1: Layer0のフォロー欄から各20件取得
  Layer2: Layer1のフォロー欄から各20件取得
  Layer3: Layer2のフォロー欄から各20件取得（最大）

優先度: Layer0 > Layer1 > Layer2 > Layer3
スクリーニング: 一次（API不要）→ 二次（投稿確認）→ 校閲エージェント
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
    primary_screen,
    secondary_screen,
)
from review_agent import review_candidates
from search_explorer import explore_by_search
from x_client import get_user_info


MAX_LAYER = 3  # 最大探索階層
FOLLOWS_PER_ACCOUNT = 20  # 各アカウントのフォロー欄から取得する件数
LAYER0_TARGET = 20  # Layer0の目標アカウント数


def _passes_primary_screen(c: Candidate, category: Category) -> bool:
    """一次判定を通過するかチェック（フォロー欄展開用の簡易版）"""
    if not c.is_blue:
        return False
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
    max_follow_depth: int = MAX_LAYER,
    category: Category = INVESTMENT,
    log=print,
) -> list[Candidate]:
    """
    Layer構造で探索 → 一次判定 → 二次判定 → 校閲 → Layer優先+スコア順で返す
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

    def _add_candidates(new_candidates: list[Candidate], layer: int) -> int:
        added = 0
        for c in new_candidates:
            if c.user_id == origin_id:
                continue
            if c.user_id in cached_ids:
                continue
            if c.user_id in following_ids:
                continue
            if c.user_id not in seen:
                c.layer = layer
                seen[c.user_id] = c
                added += 1
        return added

    # === Layer0: 検索「株クラ」から初期アカウント取得 ===
    log("\n【Layer0: 検索から取得】")
    search_candidates = explore_by_search(category=category, max_per_query=50, log=log)
    added = _add_candidates(search_candidates, layer=0)
    log(f"  Layer0: +{added} 件（累計: {len(seen)} 件）")

    # Layer0から一次判定を通過するアカウントを抽出（フォロー欄展開の起点）
    layer0_qualified = [
        c for c in search_candidates
        if c.user_id in seen and _passes_primary_screen(c, category)
    ][:LAYER0_TARGET]
    log(f"  Layer0 一次判定通過: {len(layer0_qualified)} 件（フォロー欄展開の起点）")

    # === Layer1〜3: フォロー欄から段階的に取得 ===
    current_layer_accounts = layer0_qualified

    for layer_num in range(1, max_follow_depth + 1):
        if not current_layer_accounts:
            log(f"\n  Layer{layer_num}: 展開元なし → 探索終了")
            break

        log(f"\n【Layer{layer_num}: {len(current_layer_accounts)}件のフォロー欄を探索（各{FOLLOWS_PER_ACCOUNT}件）】")
        prev_count = len(seen)
        next_layer_accounts: list[Candidate] = []

        for c in current_layer_accounts:
            sub_candidates = explore_by_following(
                c.user_id, c.username, max_results=FOLLOWS_PER_ACCOUNT, log=log
            )
            new_added = _add_candidates(sub_candidates, layer=layer_num)
            if new_added > 0:
                for sc in sub_candidates:
                    if sc.user_id in seen and _passes_primary_screen(sc, category):
                        next_layer_accounts.append(sc)

        layer_added = len(seen) - prev_count
        log(f"  Layer{layer_num} 合計: +{layer_added} 件（累計: {len(seen)} 件）")

        if layer_added == 0:
            log("  → 新規候補なし、探索終了")
            break

        # 次のLayerの展開元（最大20件）
        current_layer_accounts = next_layer_accounts[:LAYER0_TARGET]

    # === 一次判定（1回だけ） ===
    all_candidates = list(seen.values())
    primary_passed = primary_screen(
        all_candidates,
        origin_user_id=origin_id,
        following_ids=following_ids,
        category=category,
        log=log,
    )

    # Layer優先でソート（同Layer内は元の順序を維持）
    primary_passed.sort(key=lambda c: c.layer)

    # === 二次判定 → 校閲 → 不足分を追加チェック ===
    result: list[Candidate] = []
    result_ids: set[str] = set()
    tweets_map: dict[str, list[str]] = {}
    checked_idx = 0

    # 初回バッチサイズ
    batch_size = min(max(target_count * 2, 20), 40)

    while len(result) < target_count and checked_idx < len(primary_passed):
        batch = primary_passed[checked_idx:checked_idx + batch_size]
        if not batch:
            break

        layers_in_batch = set(c.layer for c in batch)
        log(f"\n  二次判定バッチ: {len(batch)} 件（Layer{min(layers_in_batch)}〜{max(layers_in_batch)}）")

        passed, new_tweets_map = secondary_screen(
            batch, category=category, log=log,
        )

        tweets_map.update(new_tweets_map)
        checked_idx += len(batch)

        # 校閲エージェント
        passed = review_candidates(passed, category, new_tweets_map, log=log)

        # 結果に追加（重複排除）
        for c in passed:
            if c.user_id not in result_ids:
                result.append(c)
                result_ids.add(c.user_id)

        log(f"  現在の結果: {len(result)}/{target_count} 件")

        if len(result) >= target_count:
            break

        # 次のバッチは不足分に合わせて調整
        shortage = target_count - len(result)
        batch_size = min(shortage * 3, 20)

    # 最終ソート: Layer優先 → 同Layer内はスコア降順
    result.sort(key=lambda c: (c.layer, -c.score))

    # 選定理由を生成
    for c in result:
        reasons = [f"Layer{c.layer}"]
        if c.matched_conditions:
            reasons.extend(c.matched_conditions)
        if c.post_check_result and c.post_check_result not in ("取得スキップ", "普通"):
            reasons.append(c.post_check_result)
        if c.reply_check_result and c.reply_check_result not in ("取得スキップ",):
            reasons.append(c.reply_check_result)
        c.reason = " / ".join(reasons) if reasons else "基本条件適合"

    result = result[:target_count]
    log(f"\n最終結果: {len(result)} 件（Layer優先+スコア順）")

    # キャッシュ保存（起点ユーザーごと）
    evaluated_ids = {c.user_id for c in all_candidates}
    save_cache(username, evaluated_ids)

    return result


def search_only_candidates(
    target_count: int = 30,
    category: Category = INVESTMENT,
    log=print,
) -> list[Candidate]:
    """
    検索のみで候補を収集する（フォロー欄探索なし・アカウント起点不要）

    検索「株クラ」→ 一次判定 → 二次判定 → 校閲 → スコア順で返す
    """
    log("【検索のみモード】")
    log(f"目標件数: {target_count} 件")

    # === 検索から候補を取得 ===
    log("\n【検索から取得】")
    search_candidates = explore_by_search(
        category=category, max_per_query=100, log=log
    )

    # 重複除去
    seen: dict[str, Candidate] = {}
    for c in search_candidates:
        if c.user_id not in seen:
            c.layer = 0
            seen[c.user_id] = c

    all_candidates = list(seen.values())
    log(f"  ユニーク候補: {len(all_candidates)} 件")

    # === 一次判定（フォロー済み除外なし） ===
    primary_passed = primary_screen(
        all_candidates,
        origin_user_id="",
        following_ids=set(),
        category=category,
        log=log,
    )

    # === 二次判定 → 校閲 → 不足分を追加チェック ===
    result: list[Candidate] = []
    result_ids: set[str] = set()
    tweets_map: dict[str, list[str]] = {}
    checked_idx = 0

    batch_size = min(max(target_count * 2, 20), 40)

    while len(result) < target_count and checked_idx < len(primary_passed):
        batch = primary_passed[checked_idx:checked_idx + batch_size]
        if not batch:
            break

        log(f"\n  二次判定バッチ: {len(batch)} 件チェック")

        passed, new_tweets_map = secondary_screen(
            batch, category=category, log=log,
        )

        tweets_map.update(new_tweets_map)
        checked_idx += len(batch)

        # 校閲エージェント
        passed = review_candidates(passed, category, new_tweets_map, log=log)

        for c in passed:
            if c.user_id not in result_ids:
                result.append(c)
                result_ids.add(c.user_id)

        log(f"  現在の結果: {len(result)}/{target_count} 件")

        if len(result) >= target_count:
            break

        shortage = target_count - len(result)
        batch_size = min(shortage * 3, 20)

    # スコア降順ソート
    result.sort(key=lambda c: c.score, reverse=True)

    # 選定理由を生成
    for c in result:
        reasons = ["検索のみ"]
        if c.matched_conditions:
            reasons.extend(c.matched_conditions)
        if c.post_check_result and c.post_check_result not in ("取得スキップ", "普通"):
            reasons.append(c.post_check_result)
        if c.reply_check_result and c.reply_check_result not in ("取得スキップ",):
            reasons.append(c.reply_check_result)
        c.reason = " / ".join(reasons) if reasons else "基本条件適合"

    result = result[:target_count]
    log(f"\n最終結果: {len(result)} 件（スコア順）")

    return result
