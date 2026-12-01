import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from data import get_protocol_stats, get_time_patterns, get_overview, get_country_distribution, COUNTRY_INFO, show_chart
from ui import configure, title, kpi, panel, tidy, y_label
from ui import COLOR_SSH, COLOR_TELNET, COLOR_NORMAL, COLOR_PEAK   # 팀 공통 색상은 ui.py에서 관리

configure()

# 상단 지표 계산 (sessions 테이블 기반 요약)
overview = get_overview().iloc[0]
total_attacks = int(overview["total_sessions"])
unique_ips = int(overview["unique_ips"])
first_day = pd.to_datetime(overview["first_ts"], utc=True).tz_convert("Asia/Seoul").date()
last_day = pd.to_datetime(overview["last_ts"], utc=True).tz_convert("Asia/Seoul").date()
collect_days = round((pd.to_datetime(overview["last_ts"], utc=True) - pd.to_datetime(overview["first_ts"], utc=True)) / pd.Timedelta(days=1))

title("🛡️ 공격 개요", f"DB 집계 기준 · {first_day} ~ {last_day} (KST)")

country_df = get_country_distribution()
known_df = country_df[country_df["country_code"].notna()].sort_values("attempts", ascending=False)
if known_df.empty:
    top_country = "-"
else:
    top = known_df.iloc[0]
    top_name = COUNTRY_INFO.get(top["country_code"], {}).get("kr", top["country"])
    top_share = top["attempts"] / known_df["attempts"].sum() * 100
    top_country = f"{top_name} ({top_share:.0f}%)"

proto_df = get_protocol_stats()

# ---- 상단 요약 카드 ----
c = st.columns(4)
kpi(c[0], "총 공격 시도", f"{total_attacks:,}")
kpi(c[1], "수집 기간", f"{collect_days}일", f"{first_day} ~ {last_day} (KST)")
kpi(c[2], "고유 공격 IP", f"{unique_ips:,}")
kpi(c[3], "최다 공격 국가", top_country, "국가가 확인된 세션 중 비율")

# ---- 시간대별 데이터 ----
time_df = get_time_patterns()
# 시간대별로 그룹화하여 합산
hourly_data = time_df.groupby('hour_of_day', as_index=False)['attempts'].sum()
hourly_data.rename(columns={'hour_of_day': '시간', 'attempts': '공격 수'}, inplace=True)

# 0~23시 누락된 시간이 있다면 채워주기
full_hours = pd.DataFrame({"시간": list(range(24))})
hourly_data = pd.merge(full_hours, hourly_data, on="시간", how="left").fillna(0)

peak_value = hourly_data["공격 수"].max()
hourly_data["구분"] = hourly_data["공격 수"].apply(
    lambda v: "피크" if v == peak_value and v > 0 else "일반"
)

# ---- 프로토콜별 데이터 ----
protocol_data = proto_df[['protocol', 'sessions']].copy()
protocol_data.columns = ["프로토콜", "공격 수"]
protocol_data["프로토콜"] = protocol_data["프로토콜"].str.upper()

# ---- 한 줄 배치: 왼쪽(시간대별) / 오른쪽(프로토콜별) ----
left, right = st.columns([2, 1])

with left:
    panel("시간대별 공격 추이")
    # 피크 시간만 빨강
    fig_hour = px.bar(
        hourly_data, x="시간", y="공격 수", color="구분",
        color_discrete_map={"일반": COLOR_NORMAL, "피크": COLOR_PEAK},
    )
    fig_hour.update_xaxes(dtick=1, title="시간")
    fig_hour.update_yaxes(title=None)
    fig_hour.update_layout(showlegend=False)
    y_label(fig_hour, "공격 수")
    show_chart(tidy(fig_hour, 400, t=30), use_container_width=True)

    if not hourly_data.empty and peak_value > 0:
        peak_hour = hourly_data.loc[hourly_data["공격 수"].idxmax(), "시간"]
        st.caption(f"🔴 피크 시간: {int(peak_hour)}시 ({int(peak_value):,}건)")
    else:
        st.caption("🔴 피크 시간: 데이터 없음")

with right:
    panel("프로토콜별 공격 비중")
    # '비중'을 보여주는 차트라서 도넛 + 아래 요약 줄로 표시
    proto_colors = {"SSH": COLOR_SSH, "TELNET": COLOR_TELNET}
    proto_names = {"SSH": "SSH", "TELNET": "Telnet"}   # 화면에 보여줄 이름
    names = [proto_names.get(p, p) for p in protocol_data["프로토콜"]]
    values = [int(v) for v in protocol_data["공격 수"]]
    colors = [proto_colors.get(p, COLOR_NORMAL) for p in protocol_data["프로토콜"]]
    total = sum(values)

    # 1) 도넛: 가운데에 전체 합계를 크게 표시
    fig_proto = go.Figure(go.Pie(
        labels=names, values=values, hole=0.7,
        sort=False, direction="clockwise",
        marker=dict(colors=colors, line=dict(color="white", width=3)),
        textinfo="none",                                   # 조각 위 글자는 숨기고 아래 요약 줄에서 보여줌
        hovertemplate="%{label}<br>%{value:,}건 (%{percent})<extra></extra>",
    ))
    fig_proto.update_layout(
        showlegend=False,
        annotations=[
            dict(text="전체 공격 수", x=0.5, y=0.59, showarrow=False, font=dict(size=13, color="#8A94A3")),
            dict(text=f"<b>{total:,}</b>", x=0.5, y=0.46, showarrow=False, font=dict(size=28)),
        ],
    )
    show_chart(tidy(fig_proto, 290), use_container_width=True)

    # 2) 요약 줄: 색 점 · 이름 · 건수 · 비율 + 얇은 비율 막대
    rows_html = ""
    for name, value, color in zip(names, values, colors):
        pct = value / total * 100 if total > 0 else 0
        rows_html += (
            '<div class="pr-row">'
            f'<span class="pr-dot" style="background:{color}"></span>'
            f'<span class="pr-name">{name}</span>'
            f'<span class="pr-cnt">{value:,}건</span>'
            f'<span class="pr-pct">{pct:.1f}%</span>'
            '</div>'
            f'<div class="pr-track"><div style="width:{pct:.1f}%;background:{color}"></div></div>'
        )
    st.markdown(
        """<style>
        .pr-row{display:flex;align-items:center;gap:8px;font-size:14px;margin-top:10px;}
        .pr-dot{width:10px;height:10px;border-radius:50%;}
        .pr-name{flex:1;font-weight:600;}
        .pr-cnt{opacity:.65;font-variant-numeric:tabular-nums;}
        .pr-pct{width:56px;text-align:right;font-weight:700;font-variant-numeric:tabular-nums;}
        .pr-track{height:6px;border-radius:3px;background:rgba(128,128,128,.18);margin-top:5px;overflow:hidden;}
        .pr-track div{height:100%;border-radius:3px;}
        </style>""" + rows_html,
        unsafe_allow_html=True,
    )
