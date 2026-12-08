"""모든 페이지가 함께 쓰는 화면 배치 도구와 팀 공통 색상.

- COLOR_...   : 팀 공통 색상 (색을 바꾸려면 여기만 고치면 됩니다)
- setup_page  : 페이지 맨 위에서 한 번 호출 (넓은 화면 + 여백 정리 + 제목)
- h           : 차트 높이를 '차트 높이(%)' 슬라이더 값에 맞춰 계산
- kpi         : 작은 요약 숫자 카드
- panel       : 차트 위에 붙는 작은 제목 (help를 주면 ? 아이콘에 설명 표시)
- tidy        : 차트 높이와 여백을 한 번에 정리
- y_label     : y축 제목을 가로 글씨로 축 위쪽에 표시

차트를 화면에 그리는 일은 data.py 의 show_chart 가 그대로 맡습니다 (휴대폰 대응 포함).
"""
import streamlit as st

# ---- 팀 공통 색상 (모든 페이지가 여기 값을 가져다 씁니다) ----
COLOR_SSH = "#3F5E8C"      # SSH = 슬레이트 블루
COLOR_TELNET = "#2BA8A0"   # Telnet = 청록
COLOR_PEAK = "#D64545"     # 최다(피크) = 빨강
COLOR_NORMAL = "#A3B1C2"   # 일반 막대 = 회색

# 모든 페이지에서 동일하게 유지되는 계층형 사이드바 내비게이션 CSS
_SIDEBAR_NAV_CSS = """<style>
/* 최상단 루트 허브: 실시간 보안 관제 단독 강조 카드 */
[data-testid="stSidebarNav"] ul li:first-child {
    overflow: visible !important;
    margin-bottom: 4px !important;
}
[data-testid="stSidebarNav"] ul li:first-child a {
    border-radius: 9px !important;
    padding: 9px 12px !important;
    border: 1px solid rgba(63, 94, 140, 0.35) !important;
    background: rgba(63, 94, 140, 0.09) !important;
    transition: all 0.15s ease;
}
[data-testid="stSidebarNav"] ul li:first-child a:hover {
    border-color: rgba(63, 94, 140, 0.62) !important;
    background: rgba(63, 94, 140, 0.14) !important;
}
[data-testid="stSidebarNav"] ul li:first-child a[aria-current="page"] {
    border-color: rgba(63, 94, 140, 0.72) !important;
    background: rgba(63, 94, 140, 0.17) !important;
    box-shadow: 0 1px 3px rgba(63, 94, 140, 0.12);
}
[data-testid="stSidebarNav"] ul li:first-child a span,
[data-testid="stSidebarNav"] ul li:first-child a p {
    font-size: 0 !important;
}
[data-testid="stSidebarNav"] ul li:first-child a span::after,
[data-testid="stSidebarNav"] ul li:first-child a p::after {
    content: "🛡️ 실시간 보안 관제";
    font-size: 14px !important;
    font-weight: 700 !important;
}

/* 루트 허브와 하위 분석 페이지 사이의 구분 소제목 */
[data-testid="stSidebarNav"] ul li:first-child::after {
    content: "세부 위협 분석";
    display: block;
    margin: 10px 4px 4px 4px;
    padding-top: 9px;
    border-top: 1px solid rgba(128, 128, 128, 0.22);
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.03em;
    opacity: 0.62;
}

/* 하위 세부 분석 페이지 트리 목록 */
[data-testid="stSidebarNav"] ul li:not(:first-child) {
    overflow: visible !important;
    position: relative;
    margin-left: 12px !important;
    padding-left: 10px !important;
    border-left: 1.5px solid rgba(128, 128, 128, 0.28) !important;
}
[data-testid="stSidebarNav"] ul li:not(:first-child)::before {
    content: "";
    position: absolute;
    left: 0;
    top: 50%;
    width: 7px;
    height: 1.5px;
    background: rgba(128, 128, 128, 0.28);
}
[data-testid="stSidebarNav"] ul li:not(:first-child) a {
    padding: 5px 10px !important;
    border-radius: 7px !important;
    font-size: 13.5px !important;
}
[data-testid="stSidebarNav"] ul li:not(:first-child) a[aria-current="page"] {
    background: rgba(63, 94, 140, 0.12) !important;
    font-weight: 700 !important;
}
</style>"""

# 한 화면에 들어오도록 여백을 정리하는 CSS
# margin-bottom: 제목·카드 아래에 다음 요소와 떨어지는 간격 (값을 키우면 더 벌어짐)
_CSS = """<style>
header[data-testid="stHeader"]{background:transparent;}
.block-container{padding-top:3rem;padding-bottom:0.5rem;}
div[data-testid="stVerticalBlock"]{gap:0.75rem;}
h1,h2,h3,p,li,.hg-title{word-break:keep-all!important;}
.hg-title{font-size:26px;font-weight:700;line-height:1.3;margin-bottom:1.7rem;}
.hg-title span{font-size:13px;font-weight:400;opacity:.6;margin-left:10px;}
.hg-kpi{border:1px solid rgba(128,128,128,.25);border-radius:10px;padding:10px 16px;margin-bottom:1.9rem;}
.hg-kpi .l{font-size:13px;opacity:.7;margin-bottom:2px;}
.hg-kpi .v{font-size:24px;font-weight:700;line-height:1.3;}
.hg-kpi .s{font-size:12px;opacity:.6;margin-top:2px;}
@media (max-width:640px){
  .hg-title{font-size:22px;}
  .hg-title span{display:block;margin-left:0;margin-top:4px;}
  .hg-kpi{margin-bottom:0.9rem;}
}
</style>"""


def configure():
    """넓은 화면 설정 + 계층형 사이드바 + '차트 높이' 슬라이더. 페이지에서 가장 먼저 호출합니다."""
    st.set_page_config(page_title="허니팟 대시보드", layout="wide")
    st.markdown(_SIDEBAR_NAV_CSS, unsafe_allow_html=True)
    saved = st.session_state.get("hg_scale", 100)
    st.session_state["hg_scale"] = st.sidebar.slider(
        "차트 높이 (%)", 60, 140, saved, 5,
        help="화면에 스크롤이 생기면 값을 낮추고, 아래가 비면 값을 높이세요.",
    )
    st.sidebar.caption("🔍 차트에 마우스를 올리고 오른쪽 위 ⛶ 버튼을 누르면 크게 볼 수 있습니다.")


def title(text, caption=""):
    """페이지 제목과 그 옆 작은 설명"""
    st.markdown(
        f'{_CSS}<div class="hg-title">{text}<span>{caption}</span></div>',
        unsafe_allow_html=True,
    )


def setup_page(text, caption=""):
    """configure + title 을 한 번에 (대부분의 페이지는 이것만 부르면 됩니다)"""
    configure()
    title(text, caption)


def h(px):
    """기준 높이(px)에 슬라이더 비율을 곱한 실제 높이"""
    return int(px * st.session_state.get("hg_scale", 100) / 100)


def kpi(col, label, value, sub="&nbsp;"):
    """요약 숫자 카드 한 칸 (label: 이름, value: 큰 숫자, sub: 아래 작은 글씨)"""
    col.markdown(
        f'<div class="hg-kpi"><div class="l">{label}</div>'
        f'<div class="v">{value}</div><div class="s">{sub}</div></div>',
        unsafe_allow_html=True,
    )


def panel(text, help=None):
    """차트 위 작은 제목"""
    st.markdown(f"**{text}**", help=help)


def tidy(fig, height, t=10, b=10, l=10, r=10):
    """차트 높이와 바깥 여백 정리"""
    fig.update_layout(height=h(height), margin=dict(t=t, b=b, l=l, r=r))
    return fig


def y_label(fig, text):
    """y축 제목을 가로 글씨로 축 위쪽에 표시 (tidy에서 t=30 정도 필요)"""
    fig.add_annotation(
        text=text, xref="paper", yref="paper",
        x=0, y=1, xanchor="left", yanchor="bottom",
        showarrow=False, font=dict(size=11),
    )
    return fig
