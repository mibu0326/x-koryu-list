"""
API消費カウンター
実行中のAPI呼び出し数とツイート読み取り数を追跡する
"""


class ApiCounter:
    def __init__(self):
        self.api_calls = 0
        self.tweet_reads = 0

    def add_call(self, tweet_count: int = 0):
        self.api_calls += 1
        self.tweet_reads += tweet_count

    def reset(self):
        self.api_calls = 0
        self.tweet_reads = 0

    @property
    def estimated_cost(self) -> float:
        """月額$200 / 10,000ツイート読み取りで概算"""
        return self.tweet_reads * 0.02

    def summary(self) -> str:
        return (
            f"API呼び出し: {self.api_calls}回 / "
            f"ツイート読み取り: {self.tweet_reads}件 / "
            f"推定コスト: ${self.estimated_cost:.2f}"
        )


# グローバルカウンター
counter = ApiCounter()
