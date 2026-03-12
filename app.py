"""
メインエントリーポイント
Xアカウント名を受け取り、当日の返信先ユーザーをスプレッドシートに出力する
"""

import sys

import x_client
from extract_replied_users import (
    build_user_rows,
    deduplicate_users,
    extract_reply_targets,
)
from sheets_writer import write_rows_to_sheet


def run(username: str, log=print) -> dict:
    """
    指定ユーザーの当日の返信先アカウント一覧をスプレッドシートに出力する

    Parameters
    ----------
    username : str
        X のスクリーンネーム（@ なし）
    log : callable
        進捗メッセージの出力先（デフォルトは print）

    Returns
    -------
    dict
        {"rows": list[dict], "url": str | None, "tweet_count": int, "reply_count": int}
    """
    log(f"対象アカウント: @{username}")

    # 1. ユーザーID取得
    log("ユーザーIDを取得中...")
    user_id = x_client.get_user_id(username)
    log(f"ユーザーID: {user_id}")

    # 2. 当日の投稿を取得
    log("当日の投稿を取得中...")
    tweets = x_client.get_todays_tweets(user_id)
    log(f"取得した投稿数: {len(tweets)}")

    # 3. 返信先ユーザーIDを抽出
    replied_user_ids = extract_reply_targets(tweets)

    # 4. 重複除外
    unique_user_ids = deduplicate_users(replied_user_ids)
    log(f"交流先（重複除外後）: {len(unique_user_ids)} 件")

    if not unique_user_ids:
        log("当日の交流先が0件でした。")
        return {"rows": [], "url": None, "tweet_count": len(tweets), "reply_count": 0}

    # 5. ユーザーID → スクリーンネーム変換
    log("交流先のユーザー名を取得中...")
    id_to_username = x_client.get_usernames_by_ids(unique_user_ids)

    # 6. 出力行を生成
    rows = build_user_rows(id_to_username)

    # 7. スプレッドシートに出力
    log("スプレッドシートに書き込み中...")
    url = write_rows_to_sheet(rows, username)
    log("完了しました。")

    return {"rows": rows, "url": url, "tweet_count": len(tweets), "reply_count": len(unique_user_ids)}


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
