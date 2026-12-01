import html
import streamlit as st
import pandas as pd
from data import fetch_auth_rankings
from ui import setup_page, panel, kpi
from ui import COLOR_SSH, COLOR_TELNET   # 팀 공통 색상은 ui.py에서 관리

TOP_N = 5   # 순위 목록에 보여줄 개수 (10으로 바꾸면 Top 10까지 표시)

setup_page(f"🔑 계정 · 비밀번호 Top {TOP_N}", "DB 집계 기준 (수집 전체 기간)")

# ---- DB 데이터 연동 ----
ssh_users = fetch_auth_rankings('ssh', 'username')
telnet_users = fetch_auth_rankings('telnet', 'username')
ssh_pw = fetch_auth_rankings('ssh', 'password')
telnet_pw = fetch_auth_rankings('telnet', 'password')

# 제목 옆 ? 아이콘에 넣을 설명
NOTE_CONTROL = "봇이 로그인 창에 보낸 제어 문자 섞인 입력(`enable\\x00` 등)은 집계에서 제외했습니다."
NOTE_BAR = " 막대 길이는 각 프로토콜의 1위를 기준으로 한 상대 크기입니다."


def mask(pw):
    """비밀번호 마스킹: 앞 2글자만 보이고 나머지는 *"""
    if pw == "":
        return "(빈 값)"
    if len(pw) <= 2:
        return "*" * len(pw)
    return pw[:2] + "*" * (len(pw) - 2)


# ---- 순위 목록과 유형 비교에 쓰는 CSS ----
LIST_CSS = """<style>
.au-item{padding:6px 2px 7px;border-bottom:1px solid rgba(128,128,128,.15);}
.au-row{display:flex;align-items:center;gap:8px;font-size:14px;}
.au-num{width:20px;text-align:right;opacity:.55;font-variant-numeric:tabular-nums;}
.au-name{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;}
.au-tag{font-size:11px;padding:1px 7px;border-radius:9px;background:rgba(128,128,128,.16);opacity:.85;white-space:nowrap;}
.au-cnt{margin-left:auto;font-weight:600;font-variant-numeric:tabular-nums;white-space:nowrap;}
.au-track{height:5px;border-radius:3px;background:rgba(128,128,128,.15);margin:5px 0 0 28px;overflow:hidden;}
.au-track div{height:100%;border-radius:3px;}
.au-mono{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;}
.ty-row{display:flex;align-items:center;gap:12px;margin-bottom:10px;}
.ty-proto{width:52px;font-size:14px;font-weight:600;}
.ty-bar{flex:1;display:flex;gap:2px;height:34px;border-radius:7px;overflow:hidden;}
.ty-seg{display:flex;align-items:center;justify-content:center;min-width:42px;font-size:12px;font-weight:600;overflow:hidden;white-space:nowrap;}
.ty-legend{display:flex;flex-wrap:wrap;gap:6px 18px;font-size:13px;margin-top:4px;}
.ty-legend span.k{display:inline-flex;align-items:center;gap:6px;}
.ty-legend i{display:inline-block;width:11px;height:11px;border-radius:3px;}
.ty-legend em{font-style:normal;opacity:.6;}
</style>"""


def list_title(color, text, help=None):
    """색 점이 붙은 목록 제목 (색 점은 ui.py의 프로토콜 색을 그대로 사용)"""
    dot = (f'<span style="display:inline-block;width:10px;height:10px;border-radius:50%;'
           f'background:{color};margin-right:7px;"></span>')
    st.markdown(f"{dot}**{text}**", unsafe_allow_html=True, help=help)


def rank_list(df, color, common, show=str, mono=False):
    """순위 목록 HTML: 한 줄 = 순위 · 이름 · (공통 표시) · 건수 + 얇은 막대

    common: 두 프로토콜 상위 10위에 모두 든 항목들 (원래 값 기준)
    show:   화면에 보여줄 때 이름을 바꾸는 함수 (비밀번호는 mask)
    mono:   True면 글자 폭이 일정한 글꼴 사용 (가려진 글자 수가 잘 보이도록)
    """
    name_class = "au-name au-mono" if mono else "au-name"
    if df.empty:
        return "<span style='opacity:.6'>데이터 없음</span><div style='height:14px'></div>"
    top = df["시도_횟수"].max()
    df = df.head(TOP_N)          # 화면에는 위에서 TOP_N개만 표시
    items = []
    for i, (name, count) in enumerate(zip(df["항목"], df["시도_횟수"]), start=1):
        width = max(count / top * 100, 1) if top > 0 else 0     # 1위 막대를 100%로
        tag = '<span class="au-tag">공통</span>' if name in common else ""
        items.append(
            '<div class="au-item"><div class="au-row">'
            f'<span class="au-num">{i}</span>'
            f'<span class="{name_class}">{html.escape(show(str(name)))}</span>{tag}'
            f'<span class="au-cnt">{int(count):,}건</span>'
            '</div>'
            f'<div class="au-track"><div style="width:{width:.1f}%;background:{color}"></div></div>'
            '</div>'
        )
    return LIST_CSS + "".join(items) + "<div style='height:14px'></div>"


def top_card(col, label, df, show=str):
    """요약 카드: 1위 항목과 건수, 상위 10개 중 차지하는 비율"""
    if df.empty:
        kpi(col, label, "-")
        return
    first = df.iloc[0]
    total = df["시도_횟수"].sum()
    share = first["시도_횟수"] / total * 100 if total > 0 else 0
    kpi(col, label, html.escape(show(str(first["항목"]))),
        f"{int(first['시도_횟수']):,}건 · 상위 10개의 {share:.0f}%")


def common_card(col, label, names, show=str):
    """요약 카드: 두 프로토콜 상위 10위에 모두 든 항목"""
    shown = [html.escape(show(str(n))) for n in names]
    if len(shown) > 4:
        shown = shown[:4] + [f"외 {len(names) - 4}개"]
    kpi(col, label, f"{len(names)}개", " · ".join(shown) if shown else "겹치는 항목 없음")


# ---- 비밀번호 유형 분류 ----
KEYBOARD = {"qwerty", "qwerty123", "asdf", "1q2w3e", "qazwsx", "zxcvbn"}
KNOWN_ACCOUNTS = set(ssh_users["항목"]) | set(telnet_users["항목"])
PW_TYPES = ["숫자만", "흔한 계정명과 동일", "키보드 배열", "영문 단어", "빈 값", "기타"]


def classify(pw):
    low = str(pw).lower()
    if low == "":
        return "빈 값"
    if low.isdigit():
        return "숫자만"
    if low in KNOWN_ACCOUNTS:
        return "흔한 계정명과 동일"
    if low in KEYBOARD:
        return "키보드 배열"
    if low.isalpha():
        return "영문 단어"
    return "기타"


def type_share(df, protocol):
    """유형별 시도 횟수를 합쳐서 비율(%)로 바꿈"""
    if df.empty:
        return pd.DataFrame(columns=["유형", "비율(%)", "프로토콜"])
    temp = df.copy()
    temp["유형"] = temp["항목"].map(classify)
    t = temp.groupby("유형")["시도_횟수"].sum()
    t = t.reindex(PW_TYPES, fill_value=0)
    total = t.sum()
    ratios = (t.values / total * 100).round(1) if total > 0 else [0]*len(PW_TYPES)
    return pd.DataFrame({
        "유형": t.index,
        "비율(%)": ratios,
        "프로토콜": protocol,
    })


# 유형별 색: (막대 색, 그 위 글자 색)
# 프로토콜 색(파랑·청록)과 겹치지 않는 차분한 색. 비중이 큰 두 유형만 색을 주고 나머지는 회색 농담
# 지금은 E안(모카 + 베이지). G안(플럼 + 더스티 로즈)으로 바꾸려면 위 두 줄을 아래 값으로 교체:
#     "숫자만": ("#6B4E71", "#FFFFFF"),
#     "흔한 계정명과 동일": ("#C98B9B", "#4B1528"),
TYPE_COLORS = {
    "숫자만": ("#6B4E71", "#FFFFFF"),
    "흔한 계정명과 동일": ("#C98B9B", "#4B1528"),
    "키보드 배열": ("#77828F", "#FFFFFF"),
    "영문 단어": ("#98A2AE", "#FFFFFF"),
    "빈 값": ("#BCC3CC", "#2C2C2A"),
    "기타": ("#DADEE3", "#2C2C2A"),
}


def type_stack(share):
    """유형 구성 HTML: 프로토콜마다 100% 누적 막대 한 줄 + 아래 범례(유형별 비율)"""
    table = share.pivot_table(index="유형", columns="프로토콜", values="비율(%)", aggfunc="sum").fillna(0)
    shown = [t for t in PW_TYPES if t in table.index]

    def pct(name, proto):
        return float(table.loc[name, proto]) if proto in table.columns else 0.0

    bars = ""
    for proto in ("SSH", "Telnet"):
        segs = ""
        for name in shown:
            v = pct(name, proto)
            if v <= 0:
                continue
            bg, fg = TYPE_COLORS[name]
            # 폭은 비율대로 나누되(flex), 숫자가 들어갈 최소 폭은 보장 → 모든 조각에 비율 표시
            segs += (f'<div class="ty-seg" style="flex:{v:.1f} 1 0;background:{bg};color:{fg}" '
                     f'title="{name} {v:.1f}%">{v:.1f}%</div>')
        bars += f'<div class="ty-row"><span class="ty-proto">{proto}</span><div class="ty-bar">{segs}</div></div>'

    legend = "".join(
        f'<span class="k"><i style="background:{TYPE_COLORS[name][0]}"></i>{name} '
        f'<em>SSH {pct(name, "SSH"):.1f}% · Telnet {pct(name, "Telnet"):.1f}%</em></span>'
        for name in shown
    )
    return LIST_CSS + bars + f'<div class="ty-legend">{legend}</div>' + "<div style='height:22px'></div>"


def top_type(df, protocol):
    """가장 비율이 높은 비밀번호 유형과 그 비율"""
    s = type_share(df, protocol)
    if s.empty or s["비율(%)"].max() <= 0:
        return "-", ""
    best = s.loc[s["비율(%)"].idxmax()]
    return best["유형"], f"상위 10개 시도의 {best['비율(%)']:.1f}%"


tab_user, tab_pw = st.tabs([f"계정 Top {TOP_N}", f"비밀번호 Top {TOP_N}"])

# ================= 계정 탭 =================
with tab_user:
    telnet_user_set = set(telnet_users["항목"])
    common_users = [a for a in ssh_users["항목"] if a in telnet_user_set]   # SSH 순위가 높은 순서

    c = st.columns(3)
    top_card(c[0], "SSH 최다 계정", ssh_users)
    top_card(c[1], "Telnet 최다 계정", telnet_users)
    common_card(c[2], "두 프로토콜 공통 계정", common_users)

    col1, col2 = st.columns(2)
    with col1:
        list_title(COLOR_SSH, f"SSH 계정 Top {TOP_N}", help=NOTE_CONTROL + NOTE_BAR)
        st.markdown(rank_list(ssh_users, COLOR_SSH, set(common_users)), unsafe_allow_html=True)
    with col2:
        list_title(COLOR_TELNET, f"Telnet 계정 Top {TOP_N}", help=NOTE_CONTROL + NOTE_BAR)
        st.markdown(rank_list(telnet_users, COLOR_TELNET, set(common_users)), unsafe_allow_html=True)

    st.caption(f"순위는 상위 {TOP_N}개만 표시합니다. 카드의 비율과 '공통' 표시는 상위 10개 기준이며, "
               "'공통'은 두 프로토콜의 상위 10위에 모두 든 계정입니다.")

# ================= 비밀번호 탭 =================
with tab_pw:
    telnet_pw_set = set(telnet_pw["항목"])
    common_pw = [p for p in ssh_pw["항목"] if p in telnet_pw_set]

    ssh_type, ssh_type_sub = top_type(ssh_pw, "SSH")
    tel_type, tel_type_sub = top_type(telnet_pw, "Telnet")

    c = st.columns(3)
    kpi(c[0], "SSH에서 가장 많은 유형", ssh_type, ssh_type_sub)
    kpi(c[1], "Telnet에서 가장 많은 유형", tel_type, tel_type_sub)
    common_card(c[2], "두 프로토콜 공통 비밀번호", common_pw, show=mask)

    share = pd.concat(
        [type_share(ssh_pw, "SSH"), type_share(telnet_pw, "Telnet")],
        ignore_index=True,
    )
    # 두 프로토콜 모두 0%인 유형은 숨김
    share = share[share.groupby("유형")["비율(%)"].transform("sum") > 0]

    # 위: 이 탭의 중심인 유형 구성을 폭 전체로 크게
    panel("비밀번호 유형 구성",
          help="상위 10개 비밀번호의 시도 횟수 기준 · 원문은 표시하지 않음. "
               "막대 한 줄이 그 프로토콜의 100%이고, 색이 유형입니다.")
    if share.empty:
        st.markdown("<span style='opacity:.6'>데이터 없음</span>", unsafe_allow_html=True)
    else:
        st.markdown(type_stack(share), unsafe_allow_html=True)

    # 아래: 순위 목록 2개 (계정 탭과 같은 모양)
    col_ssh, col_tel = st.columns(2)
    with col_ssh:
        list_title(COLOR_SSH, f"SSH 비밀번호 Top {TOP_N}", help=NOTE_CONTROL + NOTE_BAR)
        st.markdown(rank_list(ssh_pw, COLOR_SSH, set(common_pw), show=mask, mono=True), unsafe_allow_html=True)
    with col_tel:
        list_title(COLOR_TELNET, f"Telnet 비밀번호 Top {TOP_N}", help=NOTE_CONTROL + NOTE_BAR)
        st.markdown(rank_list(telnet_pw, COLOR_TELNET, set(common_pw), show=mask, mono=True), unsafe_allow_html=True)

    st.caption("🔒 보안을 위해 비밀번호는 앞 2글자만 표시하고 나머지는 *로 가렸습니다. "
               f"순위는 상위 {TOP_N}개만 표시하고, 유형 구성과 '공통' 표시는 상위 10개 기준입니다.")
