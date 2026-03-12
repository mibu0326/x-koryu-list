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

    # Phase 2 で埋める（スクリーニング・スコアリング）
    reason: str = ""
    score: float = 0.0
    matched_conditions: list[str] = field(default_factory=list)
    post_check_result: str = ""
    reply_check_result: str = ""

    @property
    def url(self) -> str:
        return f"https://x.com/{self.username}"

    def to_row(self) -> dict:
        """スプレッドシート出力用の辞書を返す"""
        return {
            "account_name": self.username,
            "url": self.url,
            "source_type": self.source_type,
            "discovered_from": self.discovered_from,
            "reason": self.reason,
            "score": self.score,
        }
