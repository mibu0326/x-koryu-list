"""
スクリーニングエンジン
候補アカウントに対して共通条件で判定を行う

二段階方式:
  一次判定（API不要）:
    1. フォロー済み除外
    2. プロフィール含むワード判定
    3. プロフィール除外ワード判定
    4. プロフィール外部リンク除外
    5. フォロワー上限・小規模アカウント除外
    6. フォロワー/フォローバランス
  二次判定（API必要）:
    7. 投稿頻度（直近5投稿で1日1回以上）
    8. 投稿インプレッション（平均≥フォロワー÷10）
    9. リポスト比率（25%超→NG）
    10. 投資ガチ投稿（チャート・銘柄分析 0件=OK, ≤1=許容, ≥2=NG）
    11. 投稿内容OK判定
    12. 返信行動（他人への返信1件以上 or リプ返あり）
"""

import time
from datetime import datetime, timezone

import tweepy

from api_counter import counter
from candidate import Candidate
from categories import Category
from x_client import _build_client, get_user_following


def _get_user_tweets_safe(
    client, user_id: str, tweet_fields: list[str],
    max_results: int = 5, max_retries: int = 1,
):
    """レート制限対応付きでユーザーのツイートを取得する"""
    for attempt in range(max_retries + 1):
        try:
            response = client.get_users_tweets(
                id=user_id,
                max_results=max(max_results, 5),
                tweet_fields=tweet_fields,
            )
            tweet_count = len(response.data) if response.data else 0
            counter.add_call(tweet_count)
            return response
        except tweepy.TooManyRequests:
            if attempt < max_retries:
                time.sleep(15)
            else:
                raise
        except Exception:
            raise


def get_following_ids(user_id: str, log=print) -> set[str]:
    """対象ユーザーがフォローしているアカウントのIDを取得する"""
    log("フォロー済みアカウント一覧を取得中...")
    following = get_user_following(user_id, max_results=500)
    ids = {u["user_id"] for u in following}
    log(f"  → {len(ids)} 件のフォロー済みアカウントを取得")
    return ids


# === 一次判定（API不要） ===


def check_category_profile(candidate: Candidate, category: Category) -> bool:
    """プロフィールにカテゴリ関連ワードが含まれるか"""
    text = (candidate.profile_text + " " + candidate.display_name).lower()
    for kw in category.profile_keywords:
        if kw.lower() in text:
            return True
    return False


def check_profile_exclusion(candidate: Candidate, category: Category) -> str | None:
    """プロフィールに除外ワード/除外リンクが含まれていないか。含まれていたら理由を返す"""
    text = (candidate.profile_text + " " + candidate.display_name).lower()

    # 除外ワードチェック
    for kw in category.profile_exclude_keywords:
        if kw.lower() in text:
            return f"除外ワード「{kw}」"

    # 外部リンク除外チェック
    for link_kw in category.profile_exclude_links:
        if link_kw.lower() in text:
            return f"除外リンク「{link_kw}」"

    return None


def check_follower_limits(candidate: Candidate, category: Category) -> str | None:
    """フォロワー上限・小規模アカウント除外。除外理由を返す（OKならNone）"""
    if candidate.followers_count >= category.max_followers:
        return f"フォロワー{candidate.followers_count}（上限{category.max_followers}）"

    if (candidate.followers_count <= category.min_followers
            and candidate.following_count <= category.min_following):
        return f"小規模（フォロワー{candidate.followers_count}/フォロー{candidate.following_count}）"

    return None


def check_follower_balance(candidate: Candidate) -> bool:
    """フォロワー数 ÷ 10 < フォロー数"""
    if candidate.followers_count == 0:
        return True
    return (candidate.followers_count / 10) < candidate.following_count


# === 二次判定（API必要） ===


def check_detailed(
    candidate: Candidate, category: Category,
) -> tuple[str, float, str, float]:
    """
    投稿頻度・インプレッション・投稿内容・返信行動を1回のAPI呼び出しで判定

    Returns: (投稿判定テキスト, 投稿スコア, 返信判定テキスト, 返信スコア)
    """
    client = _build_client()

    try:
        response = _get_user_tweets_safe(
            client, candidate.user_id,
            ["text", "created_at", "in_reply_to_user_id", "public_metrics", "referenced_tweets"],
            max_results=5,
        )
    except Exception:
        return "取得スキップ", 0.0, "取得スキップ", 0.0

    if response.data is None:
        return "投稿なし", -1.0, "投稿なし", -1.0

    tweets = response.data
    total = len(tweets)

    # --- 投稿頻度チェック（直近5投稿） ---
    frequency_score = 0.0
    recent_5 = tweets[:5]
    if len(recent_5) >= 2 and recent_5[0].created_at and recent_5[-1].created_at:
        newest = recent_5[0].created_at
        oldest = recent_5[-1].created_at
        if newest != oldest:
            days_span = max((newest - oldest).total_seconds() / 86400, 0.1)
            posts_per_day = len(recent_5) / days_span
            if posts_per_day >= 1.0:
                frequency_score = 1.0

    # --- インプレッションチェック ---
    impression_score = 0.0
    impressions = []
    for t in tweets:
        metrics = t.public_metrics or {}
        imp = metrics.get("impression_count", 0)
        if imp > 0:
            impressions.append(imp)

    if impressions and candidate.followers_count > 0:
        avg_impression = sum(impressions) / len(impressions)
        threshold = candidate.followers_count / 10
        if avg_impression >= threshold:
            impression_score = 1.0

    # --- リポスト比率チェック ---
    # RT・引用RTの数をカウント（5件中2件以上=25%超→NG）
    repost_score = 0.0
    repost_count = 0
    for t in tweets:
        if t.referenced_tweets:
            for ref in t.referenced_tweets:
                if ref.type in ("retweeted", "quoted"):
                    repost_count += 1
                    break

    if total > 0:
        repost_ratio = repost_count / total
        if repost_ratio > 0.25:
            repost_score = -2.0
        else:
            repost_score = 0.5

    # --- 投資ガチ投稿チェック ---
    # チャート画像・銘柄分析の投稿を検出（0件=OK, ≤1=許容, ≥2=NG）
    GACHI_KEYWORDS = [
        "チャート", "ローソク足", "移動平均", "テクニカル",
        "銘柄分析", "チャート分析", "価格チャート",
        "エントリー", "利確", "損切", "約定",
    ]
    post_score = 0.0
    gachi_count = 0
    non_reply_tweets = [t for t in tweets if not t.in_reply_to_user_id]
    for t in non_reply_tweets:
        text_lower = t.text.lower()
        if any(kw.lower() in text_lower for kw in GACHI_KEYWORDS):
            gachi_count += 1

    if gachi_count >= 2:
        post_score = -2.0
    elif gachi_count == 1:
        post_score = -0.5  # 許容だがやや減点

    # OK投稿キーワードチェック
    if non_reply_tweets:
        all_text = " ".join(t.text for t in non_reply_tweets).lower()
        ok_count = sum(1 for kw in category.ok_post_keywords if kw.lower() in all_text)
        if ok_count >= 2 and gachi_count == 0:
            post_score = 2.0
        elif ok_count >= 1 and gachi_count == 0:
            post_score = 1.0

    # 投稿系の合計スコアと判定テキスト
    total_post_score = frequency_score + impression_score + post_score + repost_score
    post_parts = []
    if frequency_score > 0:
        post_parts.append("投稿頻度OK")
    if impression_score > 0:
        post_parts.append("インプレッションOK")
    if repost_score < 0:
        post_parts.append(f"リポスト多({repost_count}/{total}件)")
    if gachi_count >= 2:
        post_parts.append(f"投資ガチ投稿NG({gachi_count}件)")
    elif post_score >= 2.0:
        post_parts.append("会話しやすい投稿あり")
    elif post_score >= 1.0:
        post_parts.append("やや良好")
    post_result = " / ".join(post_parts) if post_parts else "普通"

    # --- 返信行動チェック（直近5件から） ---
    reply_to_others = 0
    reply_to_self = 0
    for t in tweets[:5]:
        if t.in_reply_to_user_id:
            if str(t.in_reply_to_user_id) != candidate.user_id:
                reply_to_others += 1
            else:
                reply_to_self += 1

    reply_score = 0.0
    if reply_to_others >= 1 or reply_to_self >= 1:
        reply_score = 2.0
        reply_result = f"返信習慣あり（他人へ{reply_to_others}件/リプ返{reply_to_self}件）"
    else:
        reply_score = -1.0
        reply_result = "返信少なめ"

    return post_result, total_post_score, reply_result, reply_score


def screen_candidates(
    candidates: list[Candidate],
    origin_user_id: str,
    following_ids: set[str],
    category: Category | None = None,
    deep_check_limit: int = 50,
    log=print,
) -> list[Candidate]:
    """
    二段階スクリーニング

    一次判定（API不要）: フォロー除外 → プロフィール → バランス → 規模
    二次判定（API必要）: 一次通過の上位 deep_check_limit 件のみ
    """
    total = len(candidates)
    log(f"\nスクリーニング開始: {total} 件の候補")

    # === 一次判定（API呼び出しなし） ===
    log("  【一次判定】")

    # 1. フォロー済み除外
    candidates = [c for c in candidates if c.user_id not in following_ids]
    log(f"  フォロー済み除外後: {len(candidates)} 件（-{total - len(candidates)}）")

    # 2. プロフィール含むワード判定
    prev = len(candidates)
    passed: list[Candidate] = []
    for c in candidates:
        if check_category_profile(c, category):
            c.matched_conditions.append(f"{category.label}プロフィール")
            passed.append(c)
    candidates = passed
    log(f"  {category.label}プロフィール判定後: {len(candidates)} 件（-{prev - len(candidates)}）")

    # 3. プロフィール除外ワード/リンク判定
    prev = len(candidates)
    passed = []
    for c in candidates:
        reason = check_profile_exclusion(c, category)
        if reason is None:
            passed.append(c)
    candidates = passed
    log(f"  除外ワード・リンク判定後: {len(candidates)} 件（-{prev - len(candidates)}）")

    # 4. フォロワー上限・小規模除外
    prev = len(candidates)
    passed = []
    for c in candidates:
        reason = check_follower_limits(c, category)
        if reason is None:
            passed.append(c)
    candidates = passed
    log(f"  フォロワー上限・小規模除外後: {len(candidates)} 件（-{prev - len(candidates)}）")

    # 5. フォロワーバランス
    prev = len(candidates)
    passed = []
    for c in candidates:
        if check_follower_balance(c):
            c.matched_conditions.append("フォロワーバランス適正")
            passed.append(c)
    candidates = passed
    log(f"  フォロワーバランス判定後: {len(candidates)} 件（-{prev - len(candidates)}）")

    log(f"  一次判定通過: {len(candidates)} 件")

    # === 二次判定（上位 deep_check_limit 件のみAPI呼び出し） ===
    check_count = min(len(candidates), deep_check_limit)
    log(f"\n  【二次判定】上位 {check_count} 件の投稿を確認中...")

    for i, c in enumerate(candidates[:check_count]):
        if (i + 1) % 10 == 0:
            log(f"    {i + 1}/{check_count} 件チェック済み")

        post_result, post_score, reply_result, reply_score = check_detailed(c, category)
        c.post_check_result = post_result
        c.score += post_score
        c.reply_check_result = reply_result
        c.score += reply_score

        if "会話しやすい" in post_result:
            c.matched_conditions.append("会話しやすい投稿")
        if "投稿頻度OK" in post_result:
            c.matched_conditions.append("投稿頻度OK")
        if "インプレッションOK" in post_result:
            c.matched_conditions.append("インプレッションOK")
        if "リポスト多" not in post_result and "ガチ投稿NG" not in post_result:
            c.matched_conditions.append("投稿内容OK")
        if "返信習慣あり" in reply_result:
            c.matched_conditions.append("返信習慣あり")

    # NG候補を除外（投資ガチ投稿NG、リポスト多、かつスコア低い候補）
    prev = len(candidates)
    candidates = [
        c
        for c in candidates
        if not (("ガチ投稿NG" in c.post_check_result or "リポスト多" in c.post_check_result)
                and c.score < 0)
    ]
    log(f"  NG候補除外後: {len(candidates)} 件（-{prev - len(candidates)}）")

    log(f"\nスクリーニング完了: {len(candidates)} 件が通過")
    return candidates
