"""
Streamlit Web UI
交流候補リスト作成アプリの画面
"""

import streamlit as st

from app import run, run_search_only
from categories import ALL_CATEGORIES, INVESTMENT

st.set_page_config(
    page_title="X 交流候補リスト作成",
    page_icon="📋",
    layout="wide",
)


def check_password() -> bool:
    """パスワード認証。正しいパスワードが入力されたら True を返す。"""
    if st.session_state.get("authenticated"):
        return True

    st.title("🔒 ログイン")
    password = st.text_input("パスワードを入力してください", type="password")
    if st.button("ログイン", type="primary"):
        if password == st.secrets["APP_PASSWORD"]:
            st.session_state["authenticated"] = True
            st.rerun()
        else:
            st.error("パスワードが正しくありません。")
    return False


if not check_password():
    st.stop()

st.title("📋 X 交流候補リスト作成")

st.warning("検索1回ごとに API 利用料金が発生します。必要な分だけ実行をお願いします。")

st.divider()

# # モード選択（現在は検索のみモード固定）
# mode = st.radio(
#     "探索モード",
#     ["アカウント起点", "検索のみ"],
#     horizontal=True,
#     help="「アカウント起点」はフォロー欄も探索します。「検索のみ」は検索結果だけで候補を取得します。",
# )

# # カテゴリ選択（現在は投資系のみ）
# category_options = {cat.label: cat for cat in ALL_CATEGORIES.values()}
# selected_label = st.radio(
#     "カテゴリ",
#     list(category_options.keys()),
#     horizontal=True,
# )
# category = category_options[selected_label]
category = INVESTMENT

# # アカウント起点モード（現在は無効）
# if mode == "アカウント起点":
#     st.caption(
#         "指定アカウントを起点に、フォロー欄を段階的に探索して交流候補を見つけます"
#     )
#     col_input1, col_input2 = st.columns([3, 1])
#     with col_input1:
#         username = st.text_input(
#             "起点 X アカウント名",
#             placeholder="example_user",
#             help="@ なしで入力してください",
#         )
#     with col_input2:
#         target_count = st.number_input(
#             "目標件数",
#             min_value=10,
#             max_value=100,
#             value=30,
#             step=10,
#         )
#     can_start = bool(username)
# else:

col_count, col_btn = st.columns([1, 2])
with col_count:
    target_count = st.number_input(
        "検索件数",
        min_value=5,
        max_value=50,
        value=20,
        step=5,
    )
with col_btn:
    st.write("")  # ボタン位置を揃えるためのスペーサー
    st.write("")
    start_clicked = st.button("検索開始", type="primary")

if start_clicked:
    status = st.status("検索中...（数分かかります）", expanded=True)
    log_area = status.empty()
    logs: list[str] = []

    def log(msg: str) -> None:
        logs.append(msg)
        log_area.code("\n".join(logs), language=None)

    try:
        result = run_search_only(target_count=target_count, category=category, log=log)

        status.update(label="完了", state="complete", expanded=False)

        # 結果サマリー
        col_m1, col_m2 = st.columns(2)
        col_m1.metric("交流候補数", f"{result['candidate_count']} 件")
        col_m2.metric("ツイート読み取り", f"{result['tweet_reads']} 件")

        if result["rows"]:
            st.subheader("交流候補一覧")
            st.dataframe(
                result["rows"],
                column_config={
                    "account_name": st.column_config.TextColumn("アカウント名"),
                    "url": st.column_config.LinkColumn("URL"),
                    "score": st.column_config.NumberColumn(
                        "スコア", format="%.1f"
                    ),
                    "source_type": st.column_config.TextColumn("探索元"),
                    "reason": st.column_config.TextColumn("選定理由"),
                    "discovered_from": st.column_config.TextColumn("発見経路"),
                },
                use_container_width=True,
                hide_index=True,
            )

            if result["url"]:
                st.success("スプレッドシートに出力しました")
                st.link_button(
                    "📊 スプレッドシートを開く",
                    result["url"],
                    type="primary",
                )
        else:
            st.info("条件に合う候補が見つかりませんでした。")

    except ValueError as e:
        status.update(label="エラー", state="error")
        st.error(f"{e}")
    except Exception as e:
        status.update(label="エラー", state="error")
        st.error(f"予期しないエラー: {e}")
