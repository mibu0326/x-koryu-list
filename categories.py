"""
カテゴリ別キーワード定義
探索・スクリーニングで使用するキーワードをカテゴリごとに管理する
"""

from dataclasses import dataclass, field


@dataclass
class Category:
    name: str
    label: str  # UI表示用
    profile_keywords: list[str] = field(default_factory=list)
    search_queries: list[str] = field(default_factory=list)
    ng_post_keywords: list[str] = field(default_factory=list)
    ok_post_keywords: list[str] = field(default_factory=list)


INVESTMENT = Category(
    name="investment",
    label="投資系",
    profile_keywords=[
        "株", "株式投資", "投資家", "トレード", "デイトレ", "スイング",
        "日本株", "米国株", "高配当", "NISA", "新NISA", "資産運用",
        "株クラ", "投資", "FX", "仮想通貨", "配当", "IPO", "ETF",
        "インデックス", "FIRE", "セミリタイア",
    ],
    search_queries=[
        "株クラ",
        "株式投資 初心者",
        "投資 勉強",
        "日本株 投資",
        "新NISA",
        "高配当 投資",
        "資産運用 始めた",
        "デイトレ 日記",
    ],
    ng_post_keywords=[
        "本日の成績", "本日の収支", "損益", "約定", "エントリー",
        "利確", "損切", "チャート分析", "テクニカル分析", "シグナル",
        "速報", "無料配信", "LINE登録", "プレゼント", "限定公開",
    ],
    ok_post_keywords=[
        "勉強", "学んだ", "悩み", "不安", "初心者", "始めた",
        "わからない", "教えて", "どう思い", "感想", "日記", "振り返り",
        "反省", "今日は", "おはよう", "頑張", "嬉しい", "つらい", "迷って",
    ],
)

BEAUTY = Category(
    name="beauty",
    label="美容系",
    profile_keywords=[
        "美容", "混合肌", "乾燥肌", "油性肌", "美容代",
        "ダイエット", "垢ぬけ", "若みえ", "若返り",
        "インナーケア", "スキンケア", "インナードライ", "ヘアメイク",
        "トレンド", "かわいい", "カワイイ", "可愛い",
        "老化", "アンチエイジング", "エイジングケア", "毛穴",
        "-5歳肌", "-3歳肌", "腸活", "ハイブラ", "プチプラ",
        "韓コス", "韓国コスメ", "美容レビュー",
        "ブルべ", "イエベ", "重課金", "コスメ", "肌管理",
    ],
    search_queries=[
        "スキンケア おすすめ",
        "美容 レビュー",
        "コスメ 購入品",
        "韓国コスメ",
        "プチプラ コスメ",
        "垢ぬけ 方法",
        "肌管理",
        "ダイエット 記録",
    ],
    ng_post_keywords=[
        "PR", "案件", "アフィリエイト", "LINE登録", "無料配信",
        "プレゼント", "限定公開", "サロン集客", "モニター募集",
        "セミナー", "コンサル", "稼げる",
    ],
    ok_post_keywords=[
        "おすすめ", "レビュー", "買った", "使ってみた", "リピ",
        "悩み", "教えて", "どう思い", "感想", "日記",
        "今日は", "おはよう", "頑張", "嬉しい", "本当に良かった",
        "迷って", "比較", "正直",
    ],
)

# カテゴリ一覧
ALL_CATEGORIES: dict[str, Category] = {
    INVESTMENT.name: INVESTMENT,
    BEAUTY.name: BEAUTY,
}
