"""
Streamlit Web UI
交流候補リスト作成アプリの画面
"""

import streamlit as st

from app import run
from categories import ALL_CATEGORIES

st.set_page_config(
    page_title="X 交流候補リスト作成",
    page_icon="📋",
    layout="wide",
)

st.title("📋 X 交流候補リスト作成")
st.caption(
    "指定アカウントを起点に、今日これから交流すべきアカウントを探索し、"
    "候補リストを Google スプレッドシートに出力します"
)

st.divider()

# カテゴリ選択
category_options = {cat.label: cat for cat in ALL_CATEGORIES.values()}
selected_label = st.radio(
    "カテゴリ",
    list(category_options.keys()),
    horizontal=True,
)
category = category_options[selected_label]

col_input1, col_input2 = st.columns([3, 1])
with col_input1:
    username = st.text_input(
        "起点 X アカウント名",
        placeholder="example_user",
        help="@ なしで入力してください",
    )
with col_input2:
    target_count = st.number_input(
        "目標件数",
        min_value=10,
        max_value=100,
        value=100,
        step=10,
    )

if st.button("探索開始", type="primary", disabled=not username):
    username = username.strip().lstrip("@")

    status = st.status("探索中...（数分かかります）", expanded=True)
    log_area = status.empty()
    logs: list[str] = []

    def log(msg: str) -> None:
        logs.append(msg)
        log_area.code("\n".join(logs), language=None)

    try:
        result = run(username, target_count=target_count, category=category, log=log)
        status.update(label="完了", state="complete", expanded=False)

        # 結果サマリー
        col_m1, col_m2, col_m3 = st.columns(3)
        col_m1.metric("交流候補数", f"{result['candidate_count']} 件")
        col_m2.metric("ツイート読み取り", f"{result['tweet_reads']} 件")
        col_m3.metric("推定コスト", f"${result['estimated_cost']:.2f}")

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
