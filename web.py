"""
Streamlit Web UI
交流リスト作成アプリの画面
"""

import streamlit as st

from app import run

st.set_page_config(page_title="X 交流リスト作成", page_icon="📋", layout="centered")

st.title("📋 X 交流リスト作成")
st.caption("指定アカウントの当日の交流先を一覧化し、Google スプレッドシートに出力します")

st.divider()

username = st.text_input(
    "X アカウント名",
    placeholder="example_user",
    help="@ なしで入力してください",
)

if st.button("実行", type="primary", disabled=not username):
    username = username.strip().lstrip("@")

    # 進捗表示エリア
    status = st.status("処理中...", expanded=True)
    log_area = status.empty()
    logs: list[str] = []

    def log(msg: str) -> None:
        logs.append(msg)
        log_area.code("\n".join(logs), language=None)

    try:
        result = run(username, log=log)
        status.update(label="完了", state="complete", expanded=False)

        # 結果サマリー
        col1, col2 = st.columns(2)
        col1.metric("取得した投稿数", result["tweet_count"])
        col2.metric("交流先アカウント数", result["reply_count"])

        if result["rows"]:
            # テーブル表示
            st.subheader("交流先一覧")
            st.dataframe(
                result["rows"],
                column_config={
                    "account_name": st.column_config.TextColumn("アカウント名"),
                    "url": st.column_config.LinkColumn("URL"),
                },
                use_container_width=True,
                hide_index=True,
            )

            # スプレッドシートリンク
            if result["url"]:
                st.success(f"スプレッドシートに出力しました")
                st.link_button(
                    "📊 スプレッドシートを開く",
                    result["url"],
                    type="primary",
                )
        else:
            st.info("当日の交流先が0件でした。")

    except ValueError as e:
        status.update(label="エラー", state="error")
        st.error(f"{e}")
    except Exception as e:
        status.update(label="エラー", state="error")
        st.error(f"予期しないエラー: {e}")
