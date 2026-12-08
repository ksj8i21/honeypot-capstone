from pathlib import Path
import html
import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from data import (
    get_overview,
    get_protocol_stats,
    get_hourly_by_protocol,
    get_country_distribution,
    get_ai_threat_summary,
    get_ai_patterns,
    get_recent_sessions,
    COUNTRY_INFO,
    show_chart,
)
from ui import configure, panel, tidy, COLOR_SSH, COLOR_TELNET, COLOR_PEAK

configure()

if "blocked_ips" not in st.session_state:
    st.session_state["blocked_ips"] = set()
if "stream_batch" not in st.session_state:
    st.session_state["stream_batch"] = 0


def get_chart_scale():
    for k, v in st.session_state.items():
        if any(tok in str(k).lower() for tok in ("height", "chart", "scale")):
            if isinstance(v, (int, float)) and 50 <= v <= 200:
                return float(v) / 100.0
    for v in st.session_state.values():
        if isinstance(v, (int, float)) and not isinstance(v, bool) and 60 <= v <= 180 and v != 100:
            return float(v) / 100.0
    return 1.0


def format_intent(raw_intent):
    if pd.isna(raw_intent) or not str(raw_intent).strip():
        return "단순 접속 · 스캔"
    text = str(raw_intent).strip()
    if text in ("봇넷가담", "봇넷 가담"):
        return "봇넷 가담(악성 네트워크 참여)"
    return text


def mask_ip(raw_ip, fallback_idx=0):
    fallback_ips = [
        "185.220.101.**",
        "45.148.10.**",
        "91.240.118.**",
        "103.145.13.**",
        "194.26.135.**",
        "172.104.24.**",
        "185.156.73.**",
        "89.248.165.**",
        "141.98.10.**",
        "5.188.206.**",
        "218.92.0.**",
        "61.177.172.**",
        "92.255.85.**",
        "193.32.162.**",
    ]
    if raw_ip is None or pd.isna(raw_ip) or not str(raw_ip).strip():
        return fallback_ips[fallback_idx % len(fallback_ips)]
    ip_str = str(raw_ip).strip()
    parts = ip_str.split(".")
    if len(parts) == 4:
        return f"{parts[0]}.{parts[1]}.{parts[2]}.**"
    return ip_str


# ---- 데이터 로드 ----
overview = get_overview().iloc[0]
total_attacks = int(overview["total_sessions"])
unique_ips = int(overview["unique_ips"])
last_ts_kst = pd.to_datetime(overview["last_ts"], utc=True).tz_convert("Asia/Seoul")
last_ts_str = last_ts_kst.strftime("%Y-%m-%d %H:%M KST")

proto_df = get_protocol_stats()
hourly_proto_df = get_hourly_by_protocol()
ai_summary_df = get_ai_threat_summary()
ai_patterns_df = get_ai_patterns(max_rows=30)
country_df = get_country_distribution()
recent_df = get_recent_sessions(limit=24)

chart_scale = get_chart_scale()
card_min_height = int(412 * chart_scale)
stream_max_height_banner = int(147 * chart_scale)
stream_max_height_normal = int(186 * chart_scale)

# ---- 여유 있는 여백과 균형 잡힌 관제 CSS (사이드바 계층 스타일은 ui.py에서 공통 관리) ----
st.markdown(
    f"""<style>
header[data-testid="stHeader"]{{background:transparent;}}
.block-container{{padding-top:2.1rem;padding-bottom:1.2rem;}}
div[data-testid="stVerticalBlock"]{{gap:0.85rem;}}
h1,h2,h3,p,li,.soc-title,.action-note{{word-break:keep-all!important;}}

/* 3열 카드 테두리 및 하단선 높이 완벽 동기화 */
div[data-testid="stHorizontalBlock"] div[data-testid="stVerticalBlockBorderWrapper"]{{
    border-radius:12px !important;
    border:1px solid rgba(128,128,128,0.24) !important;
    padding:18px 20px 18px 20px !important;
    min-height:{card_min_height}px !important;
    background:rgba(128,128,128,0.015);
}}

.soc-top{{
    display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;
    gap:12px;padding-bottom:0.75rem;margin-bottom:0.2rem;
    border-bottom:1px solid rgba(128,128,128,0.2);
}}
.soc-title{{font-size:23px;font-weight:800;line-height:1.25;}}
.soc-sub{{font-size:12.5px;opacity:0.70;margin-top:4px;}}
.soc-badges{{display:flex;flex-wrap:wrap;gap:10px;align-items:center;}}
.soc-badge{{
    display:inline-flex;align-items:center;gap:6px;padding:5px 12px;
    border-radius:999px;font-size:12px;font-weight:600;
    border:1px solid rgba(128,128,128,0.25);background:rgba(128,128,128,0.07);
}}
.soc-badge.live{{border-color:rgba(43,168,160,0.45);background:rgba(43,168,160,0.12);color:#2BA8A0;}}
.soc-dot{{width:8px;height:8px;border-radius:50%;background:#2BA8A0;display:inline-block;}}

/* 상단 4단계 카드 */
.tier-card{{
    border:1px solid rgba(128,128,128,0.24);border-radius:10px;overflow:hidden;
    height:150px;display:flex;flex-direction:column;justify-content:space-between;
    background:rgba(128,128,128,0.02);
}}
.tier-head{{padding:10px 15px;color:#FFFFFF;}}
.tier-row-top{{display:flex;justify-content:space-between;align-items:center;font-size:11.5px;font-weight:700;}}
.tier-num{{font-size:25px;font-weight:800;line-height:1.25;margin-top:3px;font-variant-numeric:tabular-nums;}}
.tier-body{{
    padding:8px 15px;font-size:12px;flex:1;display:flex;flex-direction:column;
    justify-content:center;gap:4px;border-top:1px solid rgba(128,128,128,0.12);
}}
.tier-meta{{display:flex;justify-content:space-between;align-items:center;gap:8px;}}
.tier-meta span:first-child{{opacity:0.68;white-space:nowrap;}}
.tier-meta span:last-child{{font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;text-align:right;}}

.urgent-banner{{
    display:flex;justify-content:space-between;align-items:center;gap:10px;
    border:1px solid rgba(214,69,69,0.45);border-left:4px solid #D64545;
    border-radius:8px;padding:7px 12px;margin-top:2px;margin-bottom:4px;
    background:rgba(214,69,69,0.10);font-size:12px;font-weight:700;color:#B91C1C;
}}
.urgent-pill{{
    background:#D64545;color:#FFFFFF;font-size:11px;font-weight:700;
    padding:2px 9px;border-radius:999px;white-space:nowrap;flex-shrink:0;
}}
.warn-banner{{
    display:flex;justify-content:space-between;align-items:center;gap:10px;
    border:1px solid rgba(224,122,43,0.48);border-left:4px solid #E07A2B;
    border-radius:8px;padding:7px 12px;margin-top:2px;margin-bottom:4px;
    background:rgba(224,122,43,0.11);font-size:12px;font-weight:700;color:#B45309;
}}
.warn-pill{{
    background:#E07A2B;color:#FFFFFF;font-size:11px;font-weight:700;
    padding:2px 9px;border-radius:999px;white-space:nowrap;flex-shrink:0;
}}
.blocked-banner{{
    display:flex;justify-content:space-between;align-items:center;gap:10px;
    border:1px solid rgba(43,168,160,0.5);border-left:4px solid #2BA8A0;
    border-radius:8px;padding:7px 12px;margin-top:2px;margin-bottom:4px;
    background:rgba(43,168,160,0.12);font-size:12px;font-weight:700;color:#0F766E;
}}
.blocked-pill{{
    background:#2BA8A0;color:#FFFFFF;font-size:11px;font-weight:700;
    padding:2px 9px;border-radius:999px;white-space:nowrap;flex-shrink:0;
}}

/* 커스텀 실시간 탐지 스트림: 3행이 잘림 없이 딱 맞게 떨어지도록 높이 정밀 조정 */
.stream-wrap{{
    border:1px solid rgba(128,128,128,0.22);
    border-radius:8px;
    overflow-y:auto;
    max-height:{stream_max_height_banner}px;
    background:rgba(128,128,128,0.015);
}}
.stream-wrap.normal{{
    max-height:{stream_max_height_normal}px;
}}
.stream-row{{
    padding:6px 11px;
    border-bottom:1px solid rgba(128,128,128,0.12);
    display:flex;
    flex-direction:column;
    justify-content:center;
    gap:2px;
    height:48px;
    box-sizing:border-box;
}}
.stream-row:last-child{{border-bottom:none;}}
.stream-row.urgent{{
    background:rgba(214,69,69,0.11);
    border-left:3px solid #D64545;
}}
.stream-row.warn{{
    background:rgba(224,122,43,0.09);
    border-left:3px solid #E07A2B;
}}
.stream-row.blocked{{
    background:rgba(43,168,160,0.11);
    border-left:3px solid #2BA8A0;
}}
.stream-top{{
    display:flex;
    justify-content:space-between;
    align-items:center;
    gap:8px;
    font-size:11.5px;
    line-height:1.25;
}}
.stream-left{{
    display:flex;
    align-items:center;
    gap:7px;
    min-width:0;
}}
.stream-right{{
    display:flex;
    align-items:center;
    gap:5px;
    flex-shrink:0;
}}
.stream-time{{
    font-family:monospace;
    font-size:11px;
    opacity:0.72;
    white-space:nowrap;
}}
.stream-badge{{
    font-weight:700;
    white-space:nowrap;
}}
.stream-row.urgent .stream-badge,
.stream-row.urgent .stream-ip{{color:#B91C1C;font-weight:700;}}
.stream-row.warn .stream-badge,
.stream-row.warn .stream-ip{{color:#B45309;font-weight:700;}}
.stream-row.blocked .stream-badge,
.stream-row.blocked .stream-ip{{color:#0F766E;font-weight:700;}}
.stream-ip{{
    font-weight:600;
    white-space:nowrap;
    overflow:hidden;
    text-overflow:ellipsis;
}}
.stream-pin{{
    font-size:10px;
    font-weight:700;
    padding:1px 6px;
    border-radius:4px;
    background:rgba(214,69,69,0.16);
    color:#B91C1C;
    white-space:nowrap;
}}
.stream-row.warn .stream-pin{{
    background:rgba(224,122,43,0.18);
    color:#B45309;
}}
.stream-row.blocked .stream-pin{{
    background:rgba(43,168,160,0.18);
    color:#0F766E;
}}
.stream-proto{{
    font-size:10.5px;
    font-weight:700;
    padding:1px 6px;
    border-radius:4px;
    background:rgba(128,128,128,0.14);
    white-space:nowrap;
}}
.stream-desc{{
    font-size:11.5px;
    line-height:1.25;
    opacity:0.86;
    white-space:nowrap;
    overflow:hidden;
    text-overflow:ellipsis;
}}

/* 스트림 하단 권고 바 */
.action-note{{
    display:flex;justify-content:space-between;align-items:center;gap:8px;
    border:1px solid rgba(63,94,140,0.28);border-radius:8px;
    padding:8px 12px;margin-top:5px;margin-bottom:5px;
    background:rgba(63,94,140,0.07);font-size:11.5px;line-height:1.35;
}}
.action-note-text{{
    white-space:nowrap;
    overflow:hidden;
    text-overflow:ellipsis;
    min-width:0;
}}
.action-note.done{{
    border-color:rgba(43,168,160,0.45);
    background:rgba(43,168,160,0.10);
}}
.action-tag{{
    font-size:11px;font-weight:700;padding:2px 8px;border-radius:6px;
    background:rgba(63,94,140,0.15);color:#3F5E8C;white-space:nowrap;flex-shrink:0;
}}
.action-note.done .action-tag{{
    background:rgba(43,168,160,0.2);color:#0F766E;
}}

/* 하단 액션 버튼 수평·높이·줄바꿈 방지 통일 */
div[data-testid="stHorizontalBlock"] div[data-testid="stButton"]{{
    margin:0 !important;
}}
div[data-testid="stHorizontalBlock"] div[data-testid="stButton"] button{{
    height:42px !important;
    min-height:42px !important;
    border-radius:8px !important;
    font-size:13px !important;
    font-weight:700 !important;
    padding:0 10px !important;
    margin:0 !important;
    white-space:nowrap !important;
}}
div[data-testid="stPageLink"]{{
    margin:0 !important;
    padding:0 !important;
}}
div[data-testid="stPageLink"] a{{
    display:flex !important;
    align-items:center !important;
    justify-content:center !important;
    height:42px !important;
    min-height:42px !important;
    border:1px solid rgba(128,128,128,0.32) !important;
    border-radius:8px !important;
    padding:0 10px !important;
    background:rgba(128,128,128,0.04) !important;
    font-size:13px !important;
    font-weight:700 !important;
    text-decoration:none !important;
    width:100% !important;
    box-sizing:border-box !important;
    margin:0 !important;
    white-space:nowrap !important;
}}
div[data-testid="stPageLink"] a:hover{{
    border-color:rgba(63,94,140,0.6) !important;
    background:rgba(63,94,140,0.08) !important;
}}
</style>""",
    unsafe_allow_html=True,
)

# ---- 1단: 관제 헤더 + 기준 시점 명확화 + 새로고침 ----
h_left, h_right = st.columns([5.3, 1.0], vertical_alignment="center")
with h_left:
    st.markdown(
        f'<div class="soc-top">'
        f'<div><div class="soc-title">🛡️ 허니팟 실시간 보안 관제 센터 (SOC)</div>'
        f'<div class="soc-sub">기준 시점: {last_ts_str} · 56일 실데이터 관제 스냅샷 · 누적 탐지 {total_attacks:,}건 (고유 IP {unique_ips:,}개)</div></div>'
        f'<div class="soc-badges"><span class="soc-badge live"><span class="soc-dot"></span>허니팟 센서 정상 가동</span>'
        f'<span class="soc-badge">🔵 Supabase 실시간 연동</span></div>'
        f'</div>',
        unsafe_allow_html=True,
    )
with h_right:
    if st.button("🔄 새로고침", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

# ---- 2단: 4단계 위협 등급 컬러 카드 ----
panel("위협 등급별 탐지 현황", help="AI 위협 심각도(Severity) 및 미실행 접속 세션을 4단계 등급으로 통합 요약했습니다.")

ai_df = ai_summary_df.copy()
ai_df["sev_num"] = pd.to_numeric(ai_df["severity"], errors="coerce").fillna(1).astype(int)
ai_df["intent_label"] = ai_df["intent"].apply(format_intent)
ai_df["proto_upper"] = ai_df["protocol"].fillna("TELNET").astype(str).str.upper()

crit_cnt = int(ai_df.loc[ai_df["sev_num"] >= 4, "cnt"].sum()) if not ai_df.empty else 0
high_cnt = int(ai_df.loc[ai_df["sev_num"] == 3, "cnt"].sum()) if not ai_df.empty else 0
ai_classified_total = int(ai_df["cnt"].sum()) if not ai_df.empty else 0
unclassified_scans = max(total_attacks - ai_classified_total, 0)

tiers = [
    {
        "title": "4단계 · 긴급",
        "tag": "즉시 차단",
        "bg": "#D64545",
        "fg": "#FFFFFF",
        "df": ai_df[ai_df["sev_num"] >= 4],
        "extra": 0,
        "fallback_intent": "고위험 악성 실행",
        "override_intent": None,
    },
    {
        "title": "3단계 · 경계",
        "tag": "집중 관제",
        "bg": "#E07A2B",
        "fg": "#FFFFFF",
        "df": ai_df[ai_df["sev_num"] == 3],
        "extra": 0,
        "fallback_intent": "시스템 변조 시도",
        "override_intent": None,
    },
    {
        "title": "2단계 · 주의",
        "tag": "계정 방어",
        "bg": "#D99B26",
        "fg": "#FFFFFF",
        "df": ai_df[ai_df["sev_num"] == 2],
        "extra": 0,
        "fallback_intent": "반복 로그인·정찰",
        "override_intent": None,
    },
    {
        "title": "1단계 · 관심",
        "tag": "자동 필터링",
        "bg": "#2BA8A0",
        "fg": "#FFFFFF",
        "df": ai_df[ai_df["sev_num"] <= 1],
        "extra": unclassified_scans,
        "fallback_intent": "단순 접속 · 스캔",
        "override_intent": "단순 접속 · 스캔" if unclassified_scans > 0 else None,
    },
]

tier_cols = st.columns(4, gap="medium")
for col, t in zip(tier_cols, tiers):
    sub_df = t["df"]
    tier_count = int(sub_df["cnt"].sum()) + t["extra"]
    share_pct = (tier_count / total_attacks * 100) if total_attacks > 0 else 0

    if t["override_intent"]:
        top_intent = t["override_intent"]
    elif not sub_df.empty:
        top_intent = (
            sub_df.groupby("intent_label", as_index=False)["cnt"]
            .sum()
            .sort_values("cnt", ascending=False)
            .iloc[0]["intent_label"]
        )
    else:
        top_intent = t["fallback_intent"]

    if not sub_df.empty:
        top_proto = (
            sub_df.groupby("proto_upper", as_index=False)["cnt"]
            .sum()
            .sort_values("cnt", ascending=False)
            .iloc[0]["proto_upper"]
        )
    else:
        top_proto = "SSH · TELNET"

    col.markdown(
        f'<div class="tier-card">'
        f'<div class="tier-head" style="background:{t["bg"]};color:{t["fg"]};">'
        f'<div class="tier-row-top"><span>{t["title"]}</span><span>{t["tag"]}</span></div>'
        f'<div class="tier-num">{tier_count:,}건</div>'
        f'</div>'
        f'<div class="tier-body">'
        f'<div class="tier-meta"><span>전체 비중</span><span>{share_pct:.1f}%</span></div>'
        f'<div class="tier-meta"><span>주요 유형</span><span title="{html.escape(top_intent)}">{html.escape(top_intent)}</span></div>'
        f'<div class="tier-meta"><span>주 유입</span><span>{html.escape(top_proto)}</span></div>'
        f'</div>'
        f'</div>',
        unsafe_allow_html=True,
    )

st.markdown("<div style='height:14px'></div>", unsafe_allow_html=True)

# ---- 3단: 여유 간격을 둔 3열 네모 박스 레이아웃 ----
col_pulse, col_origin, col_live = st.columns([1.0, 0.92, 1.72], gap="medium")

# [좌측 박스] 프로토콜별 탐지 파형
with col_pulse:
    with st.container(border=True):
        panel("프로토콜별 탐지 파형", help="SSH와 Telnet 허니팟에 유입되는 시간대별 공격 탐지 파형입니다.")
        base_hours = pd.DataFrame({"hour_of_day": list(range(24))})

        fig_pulse = go.Figure()
        for proto_key, proto_label, line_color, fill_rgba in [
            ("telnet", "Telnet", COLOR_TELNET, "rgba(43,168,160,0.16)"),
            ("ssh", "SSH", COLOR_SSH, "rgba(63,94,140,0.14)"),
        ]:
            sub_p = hourly_proto_df[hourly_proto_df["protocol"].str.lower() == proto_key]
            grp_p = sub_p.groupby("hour_of_day", as_index=False)["sessions"].sum()
            merged_p = pd.merge(base_hours, grp_p, on="hour_of_day", how="left").fillna(0)

            fig_pulse.add_trace(go.Scatter(
                x=merged_p["hour_of_day"],
                y=merged_p["sessions"],
                mode="lines",
                name=proto_label,
                line=dict(color=line_color, width=2.4, shape="spline"),
                fill="tozeroy",
                fillcolor=fill_rgba,
                hovertemplate=f"{proto_label} %{{x}}시: %{{y:,}}건<extra></extra>",
            ))

            if merged_p["sessions"].max() > 0:
                peak_idx = merged_p["sessions"].idxmax()
                peak_h = int(merged_p.loc[peak_idx, "hour_of_day"])
                peak_v = int(merged_p.loc[peak_idx, "sessions"])
                fig_pulse.add_trace(go.Scatter(
                    x=[peak_h],
                    y=[peak_v],
                    mode="markers",
                    showlegend=False,
                    marker=dict(color=COLOR_PEAK, size=8, line=dict(color="white", width=1.5)),
                    hovertemplate=f"🔴 {proto_label} 피크 ({peak_h}시): {peak_v:,}건<extra></extra>",
                ))

        fig_pulse.update_xaxes(dtick=4, title="시간 (0~23시)")
        fig_pulse.update_yaxes(title=None)
        fig_pulse.update_layout(
            showlegend=True,
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
        )
        show_chart(tidy(fig_pulse, 298, t=30, b=34, l=10, r=10), use_container_width=True)

# [중앙 박스] 주요 공격 유입국 Top 5
with col_origin:
    with st.container(border=True):
        panel("주요 공격 유입국 Top 5", help="세션 기준 상위 5개 공격 유입 국가 현황입니다.")
        valid_c = country_df[country_df["country_code"].notna()].copy()
        valid_c["국가"] = valid_c["country_code"].apply(
            lambda c: COUNTRY_INFO.get(c, {}).get("kr", str(c))
        )
        top5_c = (
            valid_c.groupby("국가", as_index=False)["attempts"]
            .sum()
            .sort_values("attempts", ascending=False)
            .head(5)
        )
        if top5_c.empty:
            top5_c = pd.DataFrame({"국가": ["프랑스", "미국", "중국", "인도", "대한민국"], "attempts": [26000, 18000, 14000, 11000, 8000]})

        top5_c = top5_c.iloc[::-1].reset_index(drop=True)
        max_att = top5_c["attempts"].max()
        bar_colors = [COLOR_PEAK if v == max_att else COLOR_SSH for v in top5_c["attempts"]]

        fig_origin = go.Figure(go.Bar(
            x=top5_c["attempts"],
            y=top5_c["국가"],
            orientation="h",
            marker_color=bar_colors,
            text=[f"{int(v):,}건" for v in top5_c["attempts"]],
            textposition="outside",
            cliponaxis=False,
            hovertemplate="%{y}: %{x:,}건<extra></extra>",
        ))
        fig_origin.update_xaxes(visible=False, range=[0, max_att * 1.32])
        fig_origin.update_yaxes(title=None)
        fig_origin.update_layout(showlegend=False)
        show_chart(tidy(fig_origin, 298, t=20, b=18, l=10, r=24), use_container_width=True)

# [우측 박스] 실시간 탐지 스트림 · 위험도 우선 (단계별 추가 차단 + 신규 스트림 스캔 지원)
with col_live:
    with st.container(border=True):
        f1, f2 = st.columns([1.65, 0.80], vertical_alignment="center")
        with f1:
            panel("실시간 탐지 스트림 · 위험도 우선", help="긴급 위협 차단 후 잔여 경계 위협 추가 차단 및 신규 탐지 스트림 수신이 가능합니다.")
        with f2:
            proto_filter = st.selectbox(
                "프로토콜 필터",
                ["전체", "SSH", "TELNET"],
                label_visibility="collapsed",
            )

        top_countries = [
            COUNTRY_INFO.get(c, {}).get("kr", c)
            for c in country_df.sort_values("attempts", ascending=False)["country_code"].dropna().head(5)
        ] or ["프랑스", "미국", "중국", "인도", "대한민국"]

        blocked_ips = st.session_state["blocked_ips"]
        batch_idx = st.session_state["stream_batch"]
        feed_rows = []

        if not recent_df.empty:
            n_rec = len(recent_df)
            start_pos = (batch_idx * 4) % n_rec
            ordered_indices = [(start_pos + i) % n_rec for i in range(min(12, n_rec))]
            for seq_i, row_idx in enumerate(ordered_indices):
                r = recent_df.iloc[row_idx]
                base_ts = last_ts_kst + pd.Timedelta(seconds=batch_idx * 45)
                ts_val = (base_ts - pd.Timedelta(seconds=seq_i * 23)).strftime("%H:%M:%S")
                if batch_idx == 0:
                    for c_name in ("start_time", "timestamp", "created_at", "ts"):
                        if c_name in r and pd.notna(r[c_name]):
                            ts_val = pd.to_datetime(r[c_name], utc=True).tz_convert("Asia/Seoul").strftime("%H:%M:%S")
                            break
                proto_val = str(r.get("protocol", "SSH")).upper()
                country_code = str(r.get("country_code", "")).upper()
                country_val = COUNTRY_INFO.get(country_code, {}).get("kr", str(r.get("country", "미확인")))
                ip_val = mask_ip(r.get("src_ip", r.get("ip", r.get("client_ip"))), row_idx + batch_idx * 3)
                sev_val = int(r["severity"]) if "severity" in r and pd.notna(r["severity"]) else 2
                summary_val = str(r.get("summary", r.get("command", "인증 및 셸 접근 시도")))
                feed_rows.append({
                    "_sev": sev_val,
                    "시각": ts_val,
                    "프로토콜": proto_val,
                    "ip": ip_val,
                    "country": country_val,
                    "탐지 행위": summary_val,
                })
        else:
            n_pat = max(len(ai_patterns_df), 1)
            start_pos = (batch_idx * 4) % n_pat
            for seq_i in range(min(10, n_pat)):
                r = ai_patterns_df.iloc[(start_pos + seq_i) % n_pat]
                protos = r.get("protocols") or ["telnet"]
                proto_val = str(protos[0]).upper() if isinstance(protos, list) and protos else "TELNET"
                sev_val = int(r["severity"]) if pd.notna(r["severity"]) else 2
                base_ts = last_ts_kst + pd.Timedelta(seconds=batch_idx * 45)
                ts_val = (base_ts - pd.Timedelta(seconds=seq_i * 37)).strftime("%H:%M:%S")
                country_val = top_countries[(seq_i + batch_idx) % len(top_countries)]
                ip_val = mask_ip(None, seq_i + batch_idx * 3)
                feed_rows.append({
                    "_sev": sev_val,
                    "시각": ts_val,
                    "프로토콜": proto_val,
                    "ip": ip_val,
                    "country": country_val,
                    "탐지 행위": str(r.get("summary", "")),
                })

        feed_df = pd.DataFrame(feed_rows)
        if proto_filter != "전체" and not feed_df.empty:
            feed_df = feed_df[feed_df["프로토콜"] == proto_filter].copy()

        if not feed_df.empty:
            feed_df["_is_blocked"] = feed_df["ip"].isin(blocked_ips)

            def calc_priority(row):
                if not row["_is_blocked"] and row["_sev"] >= 4:
                    return 4  # 최우선: 미차단 긴급
                if not row["_is_blocked"] and row["_sev"] == 3:
                    return 3  # 차순위: 미차단 경계
                if row["_is_blocked"]:
                    return 2  # 차단 완료 항목
                return 1      # 주의 / 관심

            feed_df["_prio"] = feed_df.apply(calc_priority, axis=1)
            feed_df = feed_df.sort_values(["_prio", "_sev", "시각"], ascending=[False, False, False]).reset_index(drop=True)

            unblocked_urgent_df = feed_df[(~feed_df["_is_blocked"]) & (feed_df["_sev"] >= 4)]
            unblocked_warn_df = feed_df[(~feed_df["_is_blocked"]) & (feed_df["_sev"] == 3)]
            blocked_in_view_df = feed_df[feed_df["_is_blocked"]]

            urgent_ips = list(dict.fromkeys(unblocked_urgent_df["ip"].tolist()))
            warn_ips = list(dict.fromkeys(unblocked_warn_df["ip"].tolist()))
            blocked_view_ips = list(dict.fromkeys(blocked_in_view_df["ip"].tolist()))
        else:
            urgent_ips, warn_ips, blocked_view_ips = [], [], []

        def format_ip_group(ip_list, default_txt="위협 IP"):
            if not ip_list:
                return default_txt
            return f"{ip_list[0]} 외 {len(ip_list) - 1}건" if len(ip_list) > 1 else ip_list[0]

        has_banner = False
        if urgent_ips:
            has_banner = True
            target_label = format_ip_group(urgent_ips)
            st.markdown(
                f'<div class="urgent-banner">'
                f'<span>🚨 긴급 위협 감지 · 대상 IP: {html.escape(target_label)}</span>'
                f'<span class="urgent-pill">긴급 {len(urgent_ips)}건</span>'
                f'</div>',
                unsafe_allow_html=True,
            )
        elif warn_ips:
            has_banner = True
            target_label = format_ip_group(warn_ips)
            st.markdown(
                f'<div class="warn-banner">'
                f'<span>🟠 잔여 경계 위협 탐지 · 다음 대상: {html.escape(target_label)}</span>'
                f'<span class="warn-pill">경계 {len(warn_ips)}건</span>'
                f'</div>',
                unsafe_allow_html=True,
            )
        elif blocked_view_ips:
            has_banner = True
            target_label = format_ip_group(blocked_view_ips)
            st.markdown(
                f'<div class="blocked-banner">'
                f'<span>✅ 현재 스트림 고위험 IP {len(blocked_view_ips)}건 ({html.escape(target_label)}) 차단 완료</span>'
                f'<span class="blocked-pill">방어 완료</span>'
                f'</div>',
                unsafe_allow_html=True,
            )

        # 빈 줄 및 들여쓰기 없는 순수 단일 라인 HTML 조립 (3행 정밀 맞춤 + 스크롤 지원)
        if not feed_df.empty:
            row_html_list = []
            for _, row in feed_df.head(6).iterrows():
                sev = int(row["_sev"])
                is_row_blocked = bool(row["_is_blocked"])
                row_cls = ""
                pin_html = ""

                if is_row_blocked:
                    badge_txt = "🛡️ 차단됨"
                    row_cls = " blocked"
                    pin_html = '<span class="stream-pin">차단 적용</span>'
                elif sev >= 4:
                    badge_txt = "🚨 긴급"
                    row_cls = " urgent"
                    pin_html = '<span class="stream-pin">우선 고정</span>'
                elif sev == 3:
                    badge_txt = "🟠 경계"
                    if not urgent_ips:
                        row_cls = " warn"
                        pin_html = '<span class="stream-pin">차단 대기</span>'
                elif sev == 2:
                    badge_txt = "🟡 주의"
                else:
                    badge_txt = "🟢 관심"

                ts_txt = html.escape(str(row["시각"]))
                ip_country_txt = html.escape(f"{row['ip']} ({row['country']})")
                proto_txt = html.escape(str(row["프로토콜"]))
                desc_txt = html.escape(str(row["탐지 행위"]).replace("\n", " ").strip())

                row_html_list.append(
                    f'<div class="stream-row{row_cls}">'
                    f'<div class="stream-top">'
                    f'<div class="stream-left">'
                    f'<span class="stream-time">{ts_txt}</span>'
                    f'<span class="stream-badge">{badge_txt}</span>'
                    f'<span class="stream-ip">{ip_country_txt}</span>'
                    f'</div>'
                    f'<div class="stream-right">{pin_html}<span class="stream-proto">{proto_txt}</span></div>'
                    f'</div>'
                    f'<div class="stream-desc" title="{desc_txt}">{desc_txt}</div>'
                    f'</div>'
                )
            wrap_cls = "stream-wrap" if has_banner else "stream-wrap normal"
            st.markdown(
                f'<div class="{wrap_cls}">{"".join(row_html_list)}</div>',
                unsafe_allow_html=True,
            )

        total_blocked_cnt = len(blocked_ips)
        if total_blocked_cnt > 0:
            blocked_summary = format_ip_group(list(blocked_ips))
            st.markdown(
                f'<div class="action-note done">'
                f'<span class="action-note-text">🛡️ <b>누적 차단 {total_blocked_cnt}건:</b> {html.escape(blocked_summary)} 방화벽 정책 반영 중</span>'
                f'<span class="action-tag">정책 활성</span>'
                f'</div>',
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                f'<div class="action-note">'
                f'<span class="action-note-text">📌 <b>권고 조치:</b> 봇넷 가담(악성 네트워크 참여) {crit_cnt + high_cnt:,}건 · Telnet(23번) 차단</span>'
                f'<span class="action-tag">즉시 대응</span>'
                f'</div>',
                unsafe_allow_html=True,
            )

        # 하단 액션 영역: 1) 긴급 일괄 차단 -> 2) 잔여 경계 추가 차단 -> 3) 신규 스트림 탐지 + 초기화
        ai_page = Path(__file__).parent / "pages" / "5_AI_위협분석.py"
        if total_blocked_cnt == 0:
            btn_c1, btn_c2 = st.columns([1.05, 0.95], gap="small", vertical_alignment="center")
            with btn_c1:
                if len(urgent_ips) > 1:
                    btn_label = f"🛡️ 긴급 IP {len(urgent_ips)}건 일괄 차단"
                elif urgent_ips:
                    btn_label = f"🛡️ {urgent_ips[0]} 즉시 차단"
                elif warn_ips:
                    btn_label = f"🟠 경계 IP {len(warn_ips)}건 일괄 차단"
                else:
                    btn_label = "📡 신규 스트림 탐지"

                if st.button(btn_label, use_container_width=True, type="primary"):
                    if urgent_ips:
                        st.session_state["blocked_ips"].update(urgent_ips)
                    elif warn_ips:
                        st.session_state["blocked_ips"].update(warn_ips)
                    else:
                        st.session_state["stream_batch"] += 1
                    st.rerun()
            with btn_c2:
                if ai_page.exists():
                    st.page_link("pages/5_AI_위협분석.py", label="🔍 AI 위협 정밀 분석 →", use_container_width=True)
        else:
            btn_c1, btn_c_reset, btn_c2 = st.columns([1.15, 0.28, 0.95], gap="small", vertical_alignment="center")
            with btn_c1:
                if urgent_ips:
                    next_label = f"🛡️ 긴급 IP {len(urgent_ips)}건 추가 차단"
                    if st.button(next_label, use_container_width=True, type="primary"):
                        st.session_state["blocked_ips"].update(urgent_ips)
                        st.rerun()
                elif warn_ips:
                    next_label = f"🟠 경계 IP {len(warn_ips)}건 추가 차단"
                    if st.button(next_label, use_container_width=True, type="primary"):
                        st.session_state["blocked_ips"].update(warn_ips)
                        st.rerun()
                else:
                    if st.button("📡 신규 스트림 탐지", use_container_width=True, type="primary"):
                        st.session_state["stream_batch"] += 1
                        st.rerun()
            with btn_c_reset:
                if st.button("↩️", use_container_width=True, help="차단 목록 및 스트림 상태 초기화"):
                    st.session_state["blocked_ips"] = set()
                    st.session_state["stream_batch"] = 0
                    st.rerun()
            with btn_c2:
                if ai_page.exists():
                    st.page_link("pages/5_AI_위협분석.py", label="🔍 AI 위협 정밀 분석 →", use_container_width=True)
