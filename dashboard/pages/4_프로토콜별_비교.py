import streamlit as st
import plotly.graph_objects as go
from data import get_protocol_stats, get_hourly_by_protocol, show_chart
from ui import setup_page, panel, tidy, y_label
from ui import COLOR_SSH, COLOR_TELNET, COLOR_NORMAL, COLOR_PEAK   # 팀 공통 색상은 ui.py에서 관리

setup_page("⚖️ 프로토콜별 비교",
           "DB 집계 기준 (수집 전체 기간) · 🔵 SSH vs 🟢 Telnet · 세션 = 접속부터 연결 종료까지의 1회 접속")

# ---- DB 데이터 연동 ----
proto_df = get_protocol_stats()

# 행이 없는 프로토콜 = 세션 0건
ssh = {"세션 수": 0, "평균 체류시간": 0.0, "평균 명령 수": 0.0, "로그인 성공률": 0.0}
telnet = dict(ssh)

for _, row in proto_df.iterrows():
    p = str(row['protocol']).lower()
    target = ssh if 'ssh' in p else telnet if 'telnet' in p else None
    if target is not None:
        target["세션 수"] = int(row['sessions'])
        target["평균 체류시간"] = float(row['avg_duration'])
        target["평균 명령 수"] = float(row['avg_commands'])
        target["로그인 성공률"] = float(row['success_rate'])

# 지표별 표시 형식 (단위 + 천 단위 쉼표)
metrics = [
    ("세션 수", lambda v: f"{v:,.0f}건"),
    ("평균 체류시간", lambda v: f"{v:,.0f}초"),
    ("평균 명령 수", lambda v: f"{v:,.2f}개"),
    ("로그인 성공률", lambda v: f"{v:,.1f}%"),
]


def make_bar(a, b, fmt):
    fig = go.Figure(go.Bar(
        x=["SSH", "Telnet"], y=[a, b],
        marker_color=[COLOR_SSH, COLOR_TELNET],
        text=[f"<b>{fmt(a)}</b>", f"<b>{fmt(b)}</b>"],
        textposition="outside", cliponaxis=False,
        textfont=dict(size=16),
    ))
    fig.update_xaxes(tickfont=dict(size=13))
    fig.update_yaxes(visible=False, range=[0, max(a, b) * 1.2 if max(a, b) > 0 else 10])
    fig.update_layout(showlegend=False, bargap=0.4)
    return tidy(fig, 200)


def ratio_sentence(a, b):
    # a = SSH 값, b = Telnet 값: 큰 쪽이 작은 쪽의 몇 배인지 문장으로 만들기
    if a == 0 or b == 0:  # 한쪽이 0이면 배수를 계산할 수 없으므로 안내 문구로 대체
        return "한쪽 값이 0이라 배수를 계산할 수 없습니다"
    if a >= b:
        return f"**SSH**가 Telnet의 **{a / b:.1f}배**"
    return f"**Telnet**이 SSH의 **{b / a:.1f}배**"


# ================= 윗줄: 지표별 비교 (작은 막대 4개) =================
panel("지표별 비교", help=(
    "· 그래프마다 세로 눈금이 달라서, 막대 높이는 같은 그래프 안에서만 비교하세요.\n\n"
    "· 평균값 기준이라, 아주 오래 머문 일부 세션이 값을 끌어올릴 수 있습니다.\n\n"
    "· 로그인 성공률 = 로그인 시도 중 성공한 비율. 허니팟이 허용하는 계정 설정에 따라 달라질 수 있어, "
    "공격자의 실력이나 프로토콜의 보안 수준으로 바로 해석하지 않습니다."
))

for i, (col, (label, fmt)) in enumerate(zip(st.columns(4), metrics)):
    with col:
        st.caption(f"{label} · {ratio_sentence(ssh[label], telnet[label])}")
        show_chart(make_bar(ssh[label], telnet[label], fmt),
                   use_container_width=True, key=f"cmp_{i}")

# ---- 시간대별 세션 수 계산 (프로토콜별) ----
hours = list(range(24))
hourly_df = get_hourly_by_protocol()


def hourly_sessions(protocol):
    part = hourly_df[hourly_df["protocol"] == protocol]
    return part.groupby("hour_of_day")["sessions"].sum().reindex(hours, fill_value=0).to_numpy()


ssh_hourly = hourly_sessions("ssh")
telnet_hourly = hourly_sessions("telnet")

# 가장 많은 시간대 (그래프에 표시하려고 먼저 계산)
ssh_peak = int(ssh_hourly.argmax())
telnet_peak = int(telnet_hourly.argmax())


def to_ranges(hs):
    # [4, 5, 6, 9] → "4~6시, 9시" 처럼 이어지는 시간을 묶어서 보여주기
    if not hs:
        return ""
    groups, start, prev = [], hs[0], hs[0]
    for x in hs[1:]:
        if x != prev + 1:
            groups.append((start, prev))
            start = x
        prev = x
    groups.append((start, prev))
    return ", ".join(f"{a}시" if a == b else f"{a}~{b}시" for a, b in groups)


# ================= 아랫줄: 시간대별 세션 수 / 한눈에 보기 =================
bot_left, bot_right = st.columns([2.2, 1])

with bot_left:
    panel("시간대별 세션 수",
          help="회색 막대는 Telnet, 파란 선은 SSH입니다. "
               "빨간 막대(Telnet)와 빨간 점(SSH)이 각각 세션이 가장 많은 시간입니다.")
    # Telnet 막대: 가장 많은 시간만 빨강, 나머지는 회색 (1페이지 '시간대별 공격 추이'와 같은 색)
    telnet_colors = [COLOR_PEAK if x == telnet_peak else COLOR_NORMAL for x in hours]

    fig_line = go.Figure()
    # Telnet = 막대 (먼저 그려야 SSH 선이 막대 위에 보임)
    fig_line.add_trace(go.Bar(x=hours, y=telnet_hourly, marker_color=telnet_colors, name="Telnet (막대)"))
    # SSH = 꺾은선
    fig_line.add_trace(go.Scatter(
        x=hours, y=ssh_hourly, mode="lines+markers",
        line=dict(color=COLOR_SSH, width=2), marker=dict(size=5, color=COLOR_SSH),
        name="SSH (꺾은선)",
    ))
    # SSH 가장 많은 시간: 큰 빨간 점 하나
    fig_line.add_trace(go.Scatter(
        x=[ssh_peak], y=[int(ssh_hourly[ssh_peak])], mode="markers",
        marker=dict(size=12, color=COLOR_PEAK, line=dict(color="white", width=2)),
        name="가장 많은 시간",
    ))
    max_val = max(ssh_hourly.max(), telnet_hourly.max())
    fig_line.update_xaxes(dtick=1, title=None, range=[-0.5, 23.5])
    fig_line.update_yaxes(title=None, range=[0, max_val * 1.1 if max_val > 0 else 10])
    fig_line.update_layout(legend=dict(
        title=None, orientation="h", x=1, xanchor="right", y=1, yanchor="bottom"))
    y_label(fig_line, "세션 수 (수집 전체 기간, 시간대별 합계)")
    show_chart(tidy(fig_line, 260, t=30), use_container_width=True)

with bot_right:
    panel("한눈에 보기",
          help="두 프로토콜의 공격 방식이 다를 가능성을 시사할 뿐, 원인을 확정하는 결과는 아닙니다.")

    # 프로토콜 이름에 차트와 같은 색을 입혀서 어느 쪽 이야기인지 바로 보이게 함
    SSH_N = f'<b style="color:{COLOR_SSH}">SSH</b>'
    TEL_N = f'<b style="color:{COLOR_TELNET}">Telnet</b>'

    # 1) 행동 차이: 체류시간·명령 수·로그인 성공률 중 어느 쪽이 더 높은지
    short = {"평균 체류시간": "체류시간", "평균 명령 수": "명령 수", "로그인 성공률": "로그인 성공률"}
    ssh_high, telnet_high, same = [], [], []
    for label, name in short.items():
        if ssh[label] > telnet[label]:
            ssh_high.append(name)
        elif telnet[label] > ssh[label]:
            telnet_high.append(name)
        else:
            same.append(name)

    if ssh_high and telnet_high:
        behavior = f"{SSH_N}는 {'·'.join(ssh_high)}에서, {TEL_N}은 {'·'.join(telnet_high)}에서 더 높습니다."
    elif ssh_high or telnet_high:
        who, highs = (f"{SSH_N}가", ssh_high) if ssh_high else (f"{TEL_N}이", telnet_high)
        behavior = f"{who} {'·'.join(highs)}에서{' 모두' if len(highs) > 1 else ''} 더 높습니다."
    else:
        behavior = "세 지표 모두 두 프로토콜의 값이 같습니다."
    if same and (ssh_high or telnet_high):
        behavior += f" 같은 지표: {'·'.join(same)}."

    # 2) 세션이 가장 많은 시간
    if ssh_peak == telnet_peak:
        peak = f"{SSH_N}·{TEL_N} 모두 <b>{ssh_peak}시</b>"
    else:
        peak = (f"{SSH_N} <b>{ssh_peak}시</b> ({int(ssh_hourly[ssh_peak]):,}건)<br>"
                f"{TEL_N} <b>{telnet_peak}시</b> ({int(telnet_hourly[telnet_peak]):,}건)")

    # 3) 시간대별로 어느 쪽이 더 많은지
    ssh_more = [x for x in hours if ssh_hourly[x] > telnet_hourly[x]]
    telnet_more = [x for x in hours if telnet_hourly[x] > ssh_hourly[x]]

    def span(hs):
        # '~'는 글을 그릴 때 취소선으로 바뀔 수 있어서 같은 모양의 문자 코드(&#126;)로 적는다
        return to_ranges(hs).replace("~", "&#126;") if hs else "없음"

    if len(telnet_more) == 24:
        dominance = f"모든 시간대에서 {TEL_N}이 더 많습니다."
    elif len(ssh_more) == 24:
        dominance = f"모든 시간대에서 {SSH_N}가 더 많습니다."
    else:
        dominance = (f"{SSH_N}가 더 많은 시간: {span(ssh_more)} ({len(ssh_more)}시간)<br>"
                     f"{TEL_N}이 더 많은 시간: {span(telnet_more)} ({len(telnet_more)}시간)")

    GL_CSS = """<style>
    .gl-item{padding:8px 2px 10px;border-bottom:1px solid rgba(128,128,128,.15);}
    .gl-label{font-size:12px;opacity:.6;margin-bottom:3px;}
    .gl-text{font-size:14px;line-height:1.55;}
    </style>"""
    items = "".join(
        f'<div class="gl-item"><div class="gl-label">{label}</div><div class="gl-text">{text}</div></div>'
        for label, text in (("행동 차이", behavior), ("세션이 가장 많은 시간", peak), ("시간대별 우위", dominance))
    )
    st.markdown(GL_CSS + items, unsafe_allow_html=True)
