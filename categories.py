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
    profile_exclude_keywords: list[str] = field(default_factory=list)
    profile_exclude_links: list[str] = field(default_factory=list)
    search_queries: list[str] = field(default_factory=list)
    ng_post_keywords: list[str] = field(default_factory=list)
    ok_post_keywords: list[str] = field(default_factory=list)
    max_followers: int = 15000  # これ以上は除外
    min_followers: int = 200    # これ以下かつmin_following以下なら除外
    min_following: int = 200    # これ以下かつmin_followers以下なら除外


INVESTMENT = Category(
    name="investment",
    label="投資系",
    profile_keywords=[
        "株", "株式投資", "投資家", "トレード", "デイトレ", "スイング",
        "日本株", "米国株", "高配当", "NISA", "新NISA", "資産運用",
        "株クラ", "投資", "配当", "IPO", "ETF",
        "インデックス", "FIRE", "セミリタイア",
        "資産", "オルカン", "S&P500", "積立",
    ],
    profile_exclude_keywords=[
        "FX", "副業", "SNS", "マーケ", "起業", "コンサル",
        "相互フォロー", "相互",
    ],
    profile_exclude_links=[
        "brain", "tips", "line", "lp",
    ],
    search_queries=[
        "株クラ",
        "株クラの輪を広げよう",
    ],
    ng_post_keywords=[
        "チャート", "銘柄分析", "テクニカル分析",
        "本日の成績", "本日の収支", "損益", "約定", "エントリー",
        "利確", "損切", "シグナル", "速報",
        "無料配信", "LINE登録", "プレゼント", "限定公開",
    ],
    ok_post_keywords=[
        "勉強", "学んだ", "悩み", "不安", "初心者", "始めた",
        "わからない", "教えて", "どう思い", "感想", "日記", "振り返り",
        "反省", "今日は", "おはよう", "頑張", "嬉しい", "つらい", "迷って",
    ],
    max_followers=15000,
    min_followers=200,
    min_following=200,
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
    profile_exclude_keywords=[
        "副業", "SNS", "マーケ", "起業", "コンサル",
        "相互フォロー", "相互",
    ],
    profile_exclude_links=[
        "brain", "tips", "line", "lp",
    ],
    search_queries=[
        "スキンケア おすすめ",
        "コスメ 購入品",
        "韓国コスメ",
        "垢ぬけ 方法",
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
    max_followers=15000,
    min_followers=200,
    min_following=200,
)

# カテゴリ一覧
ALL_CATEGORIES: dict[str, Category] = {
    INVESTMENT.name: INVESTMENT,
    BEAUTY.name: BEAUTY,
}
