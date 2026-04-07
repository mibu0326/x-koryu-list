"""
メインエントリーポイント
Xアカウントを起点に、交流すべき投資系アカウント候補を探索・スクリーニングし、
スプレッドシートに出力する
"""

import sys

from api_counter import counter
from categories import INVESTMENT, Category
from collector import collect_candidates, search_only_candidates
from sheets_writer import write_rows_to_sheet


def run(username: str, target_count: int = 100, category: Category = INVESTMENT, log=print) -> dict:
    """
    指定ユーザーを起点に交流候補リストを作成・出力する

    Parameters
    ----------
    username : str
        起点の X アカウント名（@ なし）
    target_count : int
        目標候補数（デフォルト: 100）
    log : callable
        進捗メッセージの出力先

    Returns
    -------
    dict
        {"rows": list[dict], "url": str | None, "candidate_count": int}
    """
    counter.reset()
    log(f"起点アカウント: @{username}")
    log(f"目標件数: {target_count} 件")

    # 0. Google認証を事前チェック（失敗するならAPI消費前に止める）
    log("Google認証を確認中...")
    try:
        from sheets_writer import _build_creds
        _build_creds()
        log("  → Google認証OK")
    except Exception as e:
        raise RuntimeError(f"Google認証エラー（X APIを消費する前に停止しました）: {e}")

    # 1. 探索 + スクリーニング + スコアリング
    candidates = collect_candidates(
        username, target_count=target_count, category=category, log=log
    )

    if not candidates:
        log("候補が見つかりませんでした。")
        return {
            "rows": [], "url": None, "candidate_count": 0,
            "api_calls": counter.api_calls,
            "tweet_reads": counter.tweet_reads,
            "estimated_cost": counter.estimated_cost,
        }

    # 2. 出力行を生成
    rows = [c.to_row() for c in candidates]

    # 3. スプレッドシートに出力
    log("\nスプレッドシートに書き込み中...")
    url = write_rows_to_sheet(rows, username)
    log("完了しました。")

    return {
        "rows": rows,
        "url": url,
        "candidate_count": len(candidates),
        "api_calls": counter.api_calls,
        "tweet_reads": counter.tweet_reads,
        "estimated_cost": counter.estimated_cost,
    }


def run_search_only(target_count: int = 30, category: Category = INVESTMENT, log=print) -> dict:
    """
    検索のみモード: アカウント起点なしでリプ先候補を検索する
    """
    counter.reset()
    log("【検索のみモード】")
    log(f"目標件数: {target_count} 件")

    # 0. Google認証を事前チェック
    log("Google認証を確認中...")
    try:
        from sheets_writer import _build_creds
        _build_creds()
        log("  → Google認証OK")
    except Exception as e:
        raise RuntimeError(f"Google認証エラー（X APIを消費する前に停止しました）: {e}")

    # 1. 検索のみで候補を取得
    candidates = search_only_candidates(
        target_count=target_count, category=category, log=log
    )

    if not candidates:
        log("候補が見つかりませんでした。")
        return {
            "rows": [], "url": None, "candidate_count": 0,
            "api_calls": counter.api_calls,
            "tweet_reads": counter.tweet_reads,
            "estimated_cost": counter.estimated_cost,
        }

    # 2. 出力行を生成
    rows = [c.to_row() for c in candidates]

    # 3. スプレッドシートに出力
    log("\nスプレッドシートに書き込み中...")
    url = write_rows_to_sheet(rows, "株クラ")
    log("完了しました。")

    return {
        "rows": rows,
        "url": url,
        "candidate_count": len(candidates),
        "api_calls": counter.api_calls,
        "tweet_reads": counter.tweet_reads,
        "estimated_cost": counter.estimated_cost,
    }


def main() -> None:
    if len(sys.argv) >= 2:
        username = sys.argv[1].lstrip("@")
    else:
        username = input("X アカウント名を入力してください（@ なし）: ").strip().lstrip("@")

    if not username:
        print("エラー: アカウント名が空です。")
        sys.exit(1)

    try:
        run(username)
    except ValueError as e:
        print(f"エラー: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"予期しないエラーが発生しました: {e}")
        raise


if __name__ == "__main__":
    main()
