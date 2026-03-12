"""
スクリーニングエンジン
候補アカウントに対して共通条件で判定を行う

判定順序（APIコストの安い順）:
1. フォロー済み除外（事前取得済みデータ）
2. 投資系プロフィール判定（既存データ）
3. フォロワー/フォローバランス（既存データ）
4. 投稿内容判定（API呼び出し必要）
5. 返信習慣判定（API呼び出し必要）
"""

import tweepy

from candidate import Candidate
from x_client import _build_client, get_user_following

# === 条件1: 投資系キーワード ===

INVESTMENT_KEYWORDS = [
    "株",
    "株式投資",
    "投資家",
    "トレード",
    "デイトレ",
    "スイング",
    "日本株",
    "米国株",
    "高配当",
    "NISA",
    "新NISA",
    "資産運用",
    "株クラ",
    "投資",
    "FX",
    "仮想通貨",
    "配当",
    "IPO",
    "ETF",
    "インデックス",
    "FIRE",
    "セミリタイア",
]

# === 条件3: 投稿内容判定キーワード ===

# NG投稿の傾向を示すキーワード（会話が生まれにくい）
NG_POST_KEYWORDS = [
    "本日の成績",
    "本日の収支",
    "損益",
    "約定",
    "エントリー",
    "利確",
    "損切",
    "チャート分析",
    "テクニカル分析",
    "シグナル",
    "速報",
    "無料配信",
    "LINE登録",
    "プレゼント",
    "限定公開",
]

# OK投稿の傾向を示すキーワード（会話が生まれやすい）
OK_POST_KEYWORDS = [
    "勉強",
    "学んだ",
    "悩み",
    "不安",
    "初心者",
    "始めた",
    "わからない",
    "教えて",
    "どう思い",
    "感想",
    "日記",
    "振り返り",
    "反省",
    "今日は",
    "おはよう",
    "頑張",
    "嬉しい",
    "つらい",
    "迷って",
]


def get_following_ids(user_id: str, log=print) -> set[str]:
    """
    対象ユーザーがフォローしている全アカウントのIDを取得する

    Parameters
    ----------
    user_id : str
        対象ユーザーのID

    Returns
    -------
    set[str]
        フォロー中ユーザーIDのセット
    """
    log("フォロー済みアカウント一覧を取得中...")
    following = get_user_following(user_id, max_results=5000)
    ids = {u["user_id"] for u in following}
    log(f"  → {len(ids)} 件のフォロー済みアカウントを取得")
    return ids


def check_investment_profile(candidate: Candidate) -> bool:
    """条件1: プロフィールに投資関連ワードが含まれるか"""
    text = (candidate.profile_text + " " + candidate.display_name).lower()
    for kw in INVESTMENT_KEYWORDS:
        if kw.lower() in text:
            return True
    return False


def check_follower_balance(candidate: Candidate) -> bool:
    """条件2: フォロワー数 ÷ 10 < フォロー数"""
    if candidate.followers_count == 0:
        return True  # フォロワー0は新規アカウントの可能性、一旦通す
    return (candidate.followers_count / 10) < candidate.following_count


def check_post_content(candidate: Candidate) -> tuple[str, float]:
    """
    条件3: 直近の投稿内容を確認する

    Returns
    -------
    tuple[str, float]
        (判定結果テキスト, スコア加減点)
        スコア: +値=OK傾向, -値=NG傾向
    """
    client = _build_client()

    try:
        response = client.get_users_tweets(
            id=candidate.user_id,
            max_results=20,
            tweet_fields=["text"],
        )
    except Exception:
        return "取得失敗", 0.0

    if response.data is None:
        return "投稿なし", 0.0

    texts = [t.text for t in response.data]
    all_text = " ".join(texts).lower()

    ng_count = sum(1 for kw in NG_POST_KEYWORDS if kw.lower() in all_text)
    ok_count = sum(1 for kw in OK_POST_KEYWORDS if kw.lower() in all_text)

    if ng_count >= 3 and ok_count == 0:
        return "NG傾向（会話しにくい投稿中心）", -2.0
    elif ok_count >= 2:
        return "OK（会話しやすい投稿あり）", 2.0
    elif ok_count >= 1:
        return "やや良好", 1.0
    else:
        return "普通", 0.0


def check_reply_behavior(candidate: Candidate) -> tuple[str, float]:
    """
    条件4: 返信習慣があるかを確認する

    Returns
    -------
    tuple[str, float]
        (判定結果テキスト, スコア加減点)
    """
    client = _build_client()

    try:
        response = client.get_users_tweets(
            id=candidate.user_id,
            max_results=20,
            tweet_fields=["in_reply_to_user_id", "referenced_tweets"],
        )
    except Exception:
        return "取得失敗", 0.0

    if response.data is None:
        return "投稿なし", 0.0

    reply_count = 0
    for tweet in response.data:
        if tweet.in_reply_to_user_id:
            reply_count += 1

    total = len(response.data)
    if total == 0:
        return "投稿なし", 0.0

    reply_ratio = reply_count / total

    if reply_ratio >= 0.3:
        return f"返信習慣あり（{reply_count}/{total}件）", 2.0
    elif reply_ratio >= 0.1:
        return f"返信あり（{reply_count}/{total}件）", 1.0
    else:
        return f"返信少なめ（{reply_count}/{total}件）", -1.0


def screen_candidates(
    candidates: list[Candidate],
    origin_user_id: str,
    following_ids: set[str],
    log=print,
) -> list[Candidate]:
    """
    候補リストをスクリーニングする

    APIコストの安い条件から順にチェックし、
    不合格の候補は早期に除外する

    Parameters
    ----------
    candidates : list[Candidate]
        探索で見つかった候補リスト
    origin_user_id : str
        起点ユーザーのID
    following_ids : set[str]
        起点ユーザーがフォロー済みのユーザーIDセット
    log : callable
        進捗出力

    Returns
    -------
    list[Candidate]
        スクリーニング通過した候補リスト
    """
    total = len(candidates)
    log(f"\nスクリーニング開始: {total} 件の候補")

    # フェーズ1: フォロー済み除外（コスト: 0）
    candidates = [c for c in candidates if c.user_id not in following_ids]
    log(f"  フォロー済み除外後: {len(candidates)} 件（-{total - len(candidates)}）")

    # フェーズ2: 条件1 - 投資系プロフィール判定（コスト: 0）
    prev = len(candidates)
    passed: list[Candidate] = []
    for c in candidates:
        if check_investment_profile(c):
            c.matched_conditions.append("投資系プロフィール")
            passed.append(c)
    candidates = passed
    log(f"  投資系プロフィール判定後: {len(candidates)} 件（-{prev - len(candidates)}）")

    # フェーズ3: 条件2 - フォロワー/フォローバランス（コスト: 0）
    prev = len(candidates)
    passed = []
    for c in candidates:
        if check_follower_balance(c):
            c.matched_conditions.append("フォロワーバランス適正")
            passed.append(c)
    candidates = passed
    log(f"  フォロワーバランス判定後: {len(candidates)} 件（-{prev - len(candidates)}）")

    # フェーズ4: 条件3 & 4 - 投稿内容 + 返信習慣（コスト: 高）
    # 上位候補のみ詳細チェック（API節約）
    log(f"  投稿内容・返信習慣を詳細チェック中（最大150件）...")
    check_limit = 150
    for i, c in enumerate(candidates[:check_limit]):
        if (i + 1) % 20 == 0:
            log(f"    {i + 1}/{min(len(candidates), check_limit)} 件チェック済み")

        # 条件3: 投稿内容
        post_result, post_score = check_post_content(c)
        c.post_check_result = post_result
        c.score += post_score

        # 条件4: 返信習慣
        reply_result, reply_score = check_reply_behavior(c)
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
