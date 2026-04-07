"""
校閲エージェント
二次判定後の候補をClaude APIで総合評価する

評価観点:
  - 会話しやすい雰囲気か
  - ガチトレーダー/業者ではなく仲間になれそうか
  - 投稿の自然さ・人間味
  - 交流意欲の高さ
"""

import os

import anthropic

from candidate import Candidate
from categories import Category


def _get_api_key() -> str:
    """ANTHROPIC_API_KEY を取得する"""
    try:
        import streamlit as st
        if "ANTHROPIC_API_KEY" in st.secrets:
            return str(st.secrets["ANTHROPIC_API_KEY"])
    except Exception:
        pass
    key = os.getenv("ANTHROPIC_API_KEY", "")
    if not key:
        raise KeyError(
            "ANTHROPIC_API_KEY が設定されていません。"
            ".env に ANTHROPIC_API_KEY=sk-ant-... を追加してください。"
        )
    return key


def _build_prompt(candidate: Candidate, category: Category, tweets: list[str]) -> str:
    """候補の情報をもとに評価プロンプトを組み立てる"""
    tweets_text = "\n".join(f"  {i+1}. {t}" for i, t in enumerate(tweets))

    return f"""あなたはX（旧Twitter）の「株クラ」界隈に詳しいSNS分析の専門家です。

## 株クラとは
X上にある界隈の一つ。株式投資をしている人の集まりのこと。収入・資産額・積立額など、世間とは大きくかけ離れた人間の生息地。この界隈での感覚をリアルな生活に持ち出すと間違いなく引かれるためSNS上でクラスタを作り交流しあっている。

## あなたの役割
以下のアカウントが「{category.label}の話題で気軽にリプライし合える仲間」として適切かどうか評価してください。
目的はフォロー返しの可能性が高く、会話が生まれやすいアカウントを見つけることです。

## アカウント情報
- ユーザー名: @{candidate.username}
- 表示名: {candidate.display_name}
- プロフィール: {candidate.profile_text}
- フォロワー数: {candidate.followers_count}
- フォロー数: {candidate.following_count}

## 直近の投稿
{tweets_text}

## 評価基準（各2点満点、合計10点）

1. **会話しやすさ** (0-2):
   - 投稿がフレンドリーで、リプライしやすい雰囲気があるか
   - 日常の感想、悩み、学びなど「会話が生まれやすい投稿」が多いか
   - 堅すぎる分析や一方的な情報発信ではないか

2. **共感性** (0-2):
   - 「勉強になった」「悩んでいる」「嬉しい」など人間味のある投稿があるか
   - 株クラの仲間として共感できる内容か

3. **交流意欲** (0-2):
   - 他のユーザーへのリプライや会話が見られるか
   - 一方的な発信ではなく双方向のコミュニケーションをしているか
   - フォロー返しや関係構築に積極的そうか

4. **適切な距離感** (0-2):
   - 以下に該当する場合は0点:
     * チャート画像付き投稿が多い（ローソク足・移動平均線・価格軸）
     * 銘柄分析（価格・指標・数値を用いた投資判断の考察）が多い
     * 「本日の成績」「損益報告」などトレード結果の共有が中心
     * 情報商材・LINE誘導・副業勧誘の気配がある
   - 上記に該当せず、趣味として投資を楽しんでいる雰囲気なら2点

5. **継続性** (0-2):
   - 定期的に投稿しており、今後も交流が続きそうか
   - リポスト（RT）ばかりではなく自分の言葉で投稿しているか

## 回答形式（厳守）
以下のフォーマットで回答してください。余計な文章は不要です。

会話しやすさ: [0-2]
共感性: [0-2]
交流意欲: [0-2]
適切な距離感: [0-2]
継続性: [0-2]
合計: [0-10]
一言: [このアカウントの特徴を15文字以内で]"""


def _parse_response(text: str) -> tuple[float, str]:
    """Claude APIのレスポンスからスコアと一言を抽出する"""
    score = 0.0
    comment = ""

    for line in text.strip().split("\n"):
        line = line.strip()
        if line.startswith("合計:") or line.startswith("合計："):
            try:
                score = float(line.split(":")[-1].split("：")[-1].strip().split("/")[0])
            except (ValueError, IndexError):
                pass
        elif line.startswith("一言:") or line.startswith("一言："):
            comment = line.split(":", 1)[-1].split("：", 1)[-1].strip()

    return score, comment


def review_candidate(
    candidate: Candidate,
    category: Category,
    tweets: list[str],
) -> tuple[float, str]:
    """
    1件の候補をClaude APIで評価する

    Returns: (AIスコア 0-10, 一言コメント)
    """
    api_key = _get_api_key()
    client = anthropic.Anthropic(api_key=api_key)

    prompt = _build_prompt(candidate, category, tweets)

    message = client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=200,
        messages=[{"role": "user", "content": prompt}],
    )

    response_text = message.content[0].text
    return _parse_response(response_text)


def review_candidates(
    candidates: list[Candidate],
    category: Category,
    tweets_map: dict[str, list[str]],
    log=print,
) -> list[Candidate]:
    """
    候補リストをClaude APIで一括評価し、AIスコアを加算する

    Args:
        candidates: 二次判定済みの候補リスト
        category: カテゴリ
        tweets_map: {user_id: [tweet_text, ...]} 二次判定で取得済みのツイート
        log: ログ出力関数

    Returns: AIスコア加算済みの候補リスト
    """
    # APIキーが未設定なら校閲をスキップ
    try:
        _get_api_key()
    except KeyError as e:
        log(f"  ⚠ 校閲エージェントをスキップ: {e}")
        return candidates

    review_targets = [c for c in candidates if c.user_id in tweets_map]
    if not review_targets:
        log("  校閲対象なし")
        return candidates

    log(f"\n  【校閲エージェント】{len(review_targets)} 件をAI評価中...")

    reviewed = 0
    for c in review_targets:
        tweets = tweets_map.get(c.user_id, [])
        if not tweets:
            continue

        try:
            ai_score, ai_comment = review_candidate(c, category, tweets)
            # AIスコアを加算（10点満点を5点満点に正規化して加算）
            normalized = ai_score / 2.0
            c.score += normalized
            c.ai_review_score = ai_score
            c.ai_review_comment = ai_comment
            if ai_comment:
                c.matched_conditions.append(f"AI: {ai_comment}")
            reviewed += 1

            if reviewed % 5 == 0:
                log(f"    {reviewed}/{len(review_targets)} 件評価済み")

        except Exception as e:
            log(f"    @{c.username} の評価失敗: {e}")
            c.ai_review_score = -1.0
            c.ai_review_comment = "評価失敗"

    log(f"  校閲エージェント完了: {reviewed}/{len(review_targets)} 件評価")
    return candidates
