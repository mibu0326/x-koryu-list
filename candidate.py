"""
候補データ構造
探索で見つかったアカウント候補を表現する
"""

from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class Candidate:
    """交流候補アカウント"""

    user_id: str
    username: str
    display_name: str
    profile_text: str
    followers_count: int
    following_count: int
    source_type: str  # "search" | "timeline" | "follow"
    discovered_from: str  # どのアカウント/キーワードから見つけたか
    checked_at: datetime = field(default_factory=datetime.now)
    is_blue: bool = False  # ブルーバッジ（X Premium課金）
    layer: int = 0  # 探索階層（0=検索, 1=Layer1, 2=Layer2...）

    # Phase 2 で埋める（スクリーニング・スコアリング）
    reason: str = ""
    score: float = 0.0
    matched_conditions: list[str] = field(default_factory=list)
    post_check_result: str = ""
    reply_check_result: str = ""

    # Phase 3: 校閲エージェント
    ai_review_score: float = -1.0  # -1 = 未評価
    ai_review_comment: str = ""

    @property
    def url(self) -> str:
        return f"https://x.com/{self.username}"

    def to_row(self) -> dict:
        """スプレッドシート出力用の辞書を返す"""
        row = {
            "account_name": self.username,
            "url": self.url,
            "source_type": self.source_type,
            "discovered_from": self.discovered_from,
            "reason": self.reason,
            "score": self.score,
        }
        if self.ai_review_score >= 0:
            row["ai_score"] = self.ai_review_score
            row["ai_comment"] = self.ai_review_comment
        return row
