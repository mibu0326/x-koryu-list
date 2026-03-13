"""
スクリーニングエンジン
候補アカウントに対して共通条件で判定を行う

二段階方式:
  一次判定（API不要）: フォロー除外 → プロフィール → フォロワーバランス
  二次判定（API必要）: 上位候補のみ投稿内容+返信習慣を5件で判定
"""

import time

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


def check_category_profile(candidate: Candidate, category: Category) -> bool:
    """条件1: プロフィールにカテゴリ関連ワードが含まれるか"""
    text = (candidate.profile_text + " " + candidate.display_name).lower()
    for kw in category.profile_keywords:
        if kw.lower() in text:
            return True
    return False


def check_follower_balance(candidate: Candidate) -> bool:
    """条件2: フォロワー数 ÷ 10 < フォロー数"""
    if candidate.followers_count == 0:
        return True
    return (candidate.followers_count / 10) < candidate.following_count


def check_posts_and_replies(
    candidate: Candidate, category: Category,
) -> tuple[str, float, str, float]:
    """
    条件3+4: 投稿内容と返信習慣を1回のAPI呼び出しで判定する（5件取得）
    """
    client = _build_client()

    try:
        response = _get_user_tweets_safe(
            client, candidate.user_id,
            ["text", "in_reply_to_user_id", "referenced_tweets"],
            max_results=5,
        )
    except Exception:
        return "取得スキップ", 0.0, "取得スキップ", 0.0

    if response.data is None:
        return "投稿なし", 0.0, "投稿なし", 0.0

    # --- 投稿内容チェック ---
    texts = [t.text for t in response.data]
    all_text = " ".join(texts).lower()

    ng_count = sum(1 for kw in category.ng_post_keywords if kw.lower() in all_text)
    ok_count = sum(1 for kw in category.ok_post_keywords if kw.lower() in all_text)

    if ng_count >= 2 and ok_count == 0:
        post_result, post_score = "NG傾向（会話しにくい投稿中心）", -2.0
    elif ok_count >= 2:
        post_result, post_score = "OK（会話しやすい投稿あり）", 2.0
    elif ok_count >= 1:
        post_result, post_score = "やや良好", 1.0
    else:
        post_result, post_score = "普通", 0.0

    # --- 返信習慣チェック ---
    reply_count = sum(1 for t in response.data if t.in_reply_to_user_id)
    total = len(response.data)

    if total == 0:
        reply_result, reply_score = "投稿なし", 0.0
    else:
        reply_ratio = reply_count / total
        if reply_ratio >= 0.3:
            reply_result, reply_score = f"返信習慣あり（{reply_count}/{total}件）", 2.0
        elif reply_ratio >= 0.1:
            reply_result, reply_score = f"返信あり（{reply_count}/{total}件）", 1.0
        else:
            reply_result, reply_score = f"返信少なめ（{reply_count}/{total}件）", -1.0

    return post_result, post_score, reply_result, reply_score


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

    一次判定（API不要）: フォロー除外 → プロフィール → バランス
    二次判定（API必要）: 一次通過の上位 deep_check_limit 件のみ
    """
    total = len(candidates)
    log(f"\nスクリーニング開始: {total} 件の候補")

    # === 一次判定（API呼び出しなし） ===
    log("  【一次判定】")

    # フォロー済み除外
    candidates = [c for c in candidates if c.user_id not in following_ids]
    log(f"  フォロー済み除外後: {len(candidates)} 件（-{total - len(candidates)}）")

    # プロフィール判定
    prev = len(candidates)
    passed: list[Candidate] = []
    for c in candidates:
        if check_category_profile(c, category):
            c.matched_conditions.append(f"{category.label}プロフィール")
            passed.append(c)
    candidates = passed
    log(f"  {category.label}プロフィール判定後: {len(candidates)} 件（-{prev - len(candidates)}）")

    # フォロワーバランス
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

        post_result, post_score, reply_result, reply_score = check_posts_and_replies(c, category)
        c.post_check_result = post_result
        c.score += post_score
        c.reply_check_result = reply_result
        c.score += reply_score

        if post_result.startswith("OK"):
            c.matched_conditions.append("会話しやすい投稿")
        if "返信習慣あり" in reply_result:
            c.matched_conditions.append("返信習慣あり")

    # NG傾向で返信もない候補を除外
    prev = len(candidates)
    candidates = [
        c
        for c in candidates
        if not (c.post_check_result.startswith("NG") and c.score < 0)
    ]
    log(f"  NG候補除外後: {len(candidates)} 件（-{prev - len(candidates)}）")

    log(f"\nスクリーニング完了: {len(candidates)} 件が通過")
    return candidates
