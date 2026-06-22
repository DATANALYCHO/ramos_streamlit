import datetime as dt

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
import yfinance as yf


st.set_page_config(
    page_title="국내 주식 10종목 대시보드",
    page_icon="📈",
    layout="wide",
)

st.markdown(
    """
    <style>
    .block-container {padding-top: 1.8rem; padding-bottom: 2rem;}
    .hero {
        background: linear-gradient(135deg, #0f172a 0%, #1e293b 45%, #0f766e 100%);
        color: white;
        padding: 28px 28px 22px 28px;
        border-radius: 24px;
        margin-bottom: 20px;
        box-shadow: 0 18px 50px rgba(15, 23, 42, 0.25);
    }
    .hero h1 {margin: 0; font-size: 2.0rem;}
    .hero p {margin: 8px 0 0 0; opacity: 0.9; font-size: 1rem;}
    div[data-testid="metric-container"] {
        background: white;
        border: 1px solid rgba(148, 163, 184, 0.25);
        padding: 14px 16px;
        border-radius: 18px;
        box-shadow: 0 10px 30px rgba(15, 23, 42, 0.05);
    }
    </style>
    """,
    unsafe_allow_html=True,
)


TICKERS = {
    "삼성전자": "005930.KS",
    "SK하이닉스": "000660.KS",
    "LG에너지솔루션": "373220.KS",
    "현대차": "005380.KS",
    "기아": "000270.KS",
    "NAVER": "035420.KS",
    "카카오": "035720.KS",
    "POSCO홀딩스": "005490.KS",
    "삼성바이오로직스": "207940.KS",
    "셀트리온": "068270.KS",
}


@st.cache_data(ttl=1800, show_spinner=False)
def load_prices(period: str = "1y") -> pd.DataFrame:
    data = yf.download(
        list(TICKERS.values()),
        period=period,
        group_by="ticker",
        auto_adjust=True,
        threads=True,
        progress=False,
    )

    frames = []
    for name, ticker in TICKERS.items():
        if ticker not in data.columns.get_level_values(0):
            continue
        close = data[ticker]["Close"].rename(name).to_frame()
        frames.append(close)

    if not frames:
        return pd.DataFrame()

    prices = pd.concat(frames, axis=1).dropna(how="all")
    prices.index = pd.to_datetime(prices.index)
    return prices


def calc_summary(prices: pd.DataFrame) -> pd.DataFrame:
    latest = prices.ffill().iloc[-1]
    first = prices.ffill().iloc[0]
    prev = prices.ffill().iloc[-2] if len(prices) > 1 else latest
    return pd.DataFrame(
        {
            "종목": latest.index,
            "현재가": latest.values,
            "전일대비": latest.values - prev.values,
            "전일대비%": ((latest.values / prev.values) - 1) * 100,
            "기간수익률%": ((latest.values / first.values) - 1) * 100,
        }
    ).sort_values("기간수익률%", ascending=False)


st.markdown(
    """
    <div class="hero">
      <h1>국내 주식 10개 데이터 대시보드</h1>
      <p>한국거래소 상장 종목 10개를 기준으로 기간별 성과, 시세 추이, 수익률 순위를 한 화면에 확인합니다.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

with st.sidebar:
    st.header("필터")
    period = st.selectbox("조회 기간", ["1mo", "3mo", "6mo", "1y", "2y"], index=3)
    selected = st.multiselect("비교할 종목", list(TICKERS.keys()), default=list(TICKERS.keys())[:4])
    show_all = st.checkbox("10개 종목 전체 표시", value=True)

prices = load_prices(period)

if prices.empty:
    st.error("주가 데이터를 불러오지 못했습니다. 네트워크 연결과 종목 코드 상태를 확인해 주세요.")
    st.stop()

summary = calc_summary(prices)
latest_date = prices.dropna(how="all").index.max().date()

metric_cols = st.columns(4)
metric_cols[0].metric("마지막 데이터 날짜", f"{latest_date}")
metric_cols[1].metric("분석 종목 수", f"{len(summary)}개")
metric_cols[2].metric("최고 기간 수익률", f"{summary['기간수익률%'].max():.2f}%")
metric_cols[3].metric("평균 기간 수익률", f"{summary['기간수익률%'].mean():.2f}%")

left, right = st.columns([1.7, 1])

with left:
    st.subheader("종목별 가격 추이")
    plot_cols = list(TICKERS.keys()) if show_all else selected
    fig = go.Figure()
    for name in plot_cols:
        if name in prices.columns:
            fig.add_trace(
                go.Scatter(
                    x=prices.index,
                    y=prices[name],
                    mode="lines",
                    name=name,
                )
            )
    fig.update_layout(
        height=520,
        margin=dict(l=20, r=20, t=20, b=20),
        hovermode="x unified",
        template="plotly_white",
        legend_title_text="종목",
    )
    fig.update_yaxes(title_text="주가")
    st.plotly_chart(fig, use_container_width=True)

with right:
    st.subheader("기간 수익률 순위")
    bar = px.bar(
        summary,
        x="기간수익률%",
        y="종목",
        orientation="h",
        color="기간수익률%",
        color_continuous_scale="Tealgrn",
        text=summary["기간수익률%"].map(lambda x: f"{x:.1f}%"),
    )
    bar.update_layout(
        height=520,
        margin=dict(l=20, r=20, t=20, b=20),
        template="plotly_white",
        coloraxis_showscale=False,
    )
    bar.update_traces(textposition="outside", cliponaxis=False)
    st.plotly_chart(bar, use_container_width=True)

st.subheader("요약 테이블")
table = summary.copy()
table["현재가"] = table["현재가"].map(lambda x: f"{x:,.0f}")
table["전일대비"] = table["전일대비"].map(lambda x: f"{x:,.0f}")
table["전일대비%"] = table["전일대비%"].map(lambda x: f"{x:.2f}%")
table["기간수익률%"] = table["기간수익률%"].map(lambda x: f"{x:.2f}%")
st.dataframe(table, use_container_width=True, hide_index=True)

st.subheader("선택 종목 상세")
focus = st.selectbox("상세 보기", list(TICKERS.keys()), index=0)
if focus in prices.columns:
    focus_df = prices[[focus]].dropna().copy()
    focus_df["일간변동률%"] = focus_df[focus].pct_change() * 100
    c1, c2, c3 = st.columns(3)
    c1.metric("현재가", f"{focus_df[focus].iloc[-1]:,.0f} 원")
    c2.metric("최초가", f"{focus_df[focus].iloc[0]:,.0f} 원")
    c3.metric("기간수익률", f"{((focus_df[focus].iloc[-1] / focus_df[focus].iloc[0]) - 1) * 100:.2f}%")
    st.line_chart(focus_df[focus])

st.caption("데이터 소스: Yahoo Finance (`yfinance`) | 장중 데이터 지연 또는 일부 종목 누락이 있을 수 있습니다.")
