import html
import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from data import get_ai_threat_summary, get_ai_patterns, show_chart, is_mobile
from ui import setup_page, kpi, panel, tidy
from ui import COLOR_SSH, COLOR_TELNET, COLOR_PEAK, COLOR_NORMAL   # 팀 공통 색상은 ui.py에서 관리

# 심각도 라벨 및 색상: 연한 빨강 → 진한 빨강 (심각도 전용 팔레트)
SEVERITY_LABELS = {1: "1 낮음", 2: "2 주의", 3: "3 보통", 4: "4 높음", 5: "5 치명적"}
SEVERITY_COLORS = {
    1: "#F5B7AC",
    2: "#F08C7B",
    3: "#E36252",
    4: "#C93333",
    5: "#8E1B1B",
}
SEVERITY_BADGE_STYLE = {
    1: ("#FCD9D2", "#6E231B"),
    2: ("#F9A99A", "#5E1912"),
    3: ("#F07A68", "#FFFFFF"),
    4: ("#D93A3A", "#FFFFFF"),
    5: ("#8E1B1B", "#FFFFFF"),
}

# 의도 표기 통일 ('봇넷가담' -> '봇넷가담 (악성 네트워크 참여)')
INTENT_LABELS = {
    "봇넷가담": "봇넷가담 (악성 네트워크 참여)",
    "봇넷 가담": "봇넷가담 (악성 네트워크 참여)",
}

# 세로 막대 차트 X축 2줄 줄바꿈 표기 (1:1:1 열 폭에서 라벨 겹침 방지)
PROTO_X_LABELS = {
    "봇넷가담 (악성 네트워크 참여)": "봇넷가담<br>(악성 네트워크 참여)",
}

# 공격 의도 분포 색상: 최다 의도는 강조 빨강(COLOR_PEAK), 나머지는 차분한 슬레이트·회색 톤
OTHER_INTENT_COLORS = ["#5B7089", "#C5CED8", "#8D99AE", "#A3B1C2"]


def get_intent_colors(ordered_intents):
    color_map = {}
    for idx, name in enumerate(ordered_intents):
        if idx == 0:
            color_map[name] = COLOR_PEAK
        else:
            color_map[name] = OTHER_INTENT_COLORS[(idx - 1) % len(OTHER_INTENT_COLORS)]
    return color_map


def format_intent(raw_intent):
    if pd.isna(raw_intent):
        return None
    text = str(raw_intent).strip()
    return INTENT_LABELS.get(text, text)


def parse_protocols(raw_protos):
    if isinstance(raw_protos, (list, tuple, set)):
        return sorted(str(p).strip().lower() for p in raw_protos if pd.notna(p))
    if pd.isna(raw_protos):
        return []
    text = str(raw_protos).strip().strip("[]{}")
    return sorted(p.strip().strip("\"'").lower() for p in text.split(",") if p.strip())


def select_diverse_cases(df, limit=6):
    """의도별·프로토콜별로 대표 사례가 고르게 섞이도록 라운드로빈 추출"""
    if df.empty:
        return df

    ranked = df.sort_values(["severity", "sessions"], ascending=False, kind="stable").copy()
    intent_order = (
        ranked.groupby("의도", sort=False)["sessions"]
        .sum()
        .sort_values(ascending=False)
        .index.tolist()
    )

    buckets = {}
    for intent_name in intent_order:
        sub = ranked[ranked["의도"] == intent_name]
        seen_proto_key = set()
        primary_rows, rest_rows = [], []
        for idx, row in sub.iterrows():
            pkey = tuple(row["proto_list"])
            if pkey not in seen_proto_key:
                seen_proto_key.add(pkey)
                primary_rows.append(idx)
            else:
                rest_rows.append(idx)
        buckets[intent_name] = primary_rows + rest_rows

    picked_indices = []
    while len(picked_indices) < limit:
        added_in_round = False
        for intent_name in intent_order:
            if buckets[intent_name]:
                picked_indices.append(buckets[intent_name].pop(0))
                added_in_round = True
                if len(picked_indices) >= limit:
                    break
        if not added_in_round:
            break

    return ranked.loc[picked_indices]


setup_page("🤖 AI 위협분석", "DB 집계 기준 (수집 전체 기간) · AI가 분류한 공격 의도와 심각도")

# ---- DB 데이터 연동 ----
raw_ai_df = get_ai_threat_summary()

analyzed = raw_ai_df[raw_ai_df["intent"].notna()].copy()
analyzed["의도"] = analyzed["intent"].map(format_intent)
pending_count = int(raw_ai_df.loc[raw_ai_df["intent"].isna(), "cnt"].sum())

intent_by_proto = (
    analyzed.assign(프로토콜=analyzed["protocol"].map({"ssh": "SSH", "telnet": "Telnet"}).fillna(analyzed["protocol"]))
    .groupby(["의도", "프로토콜"], as_index=False)["cnt"].sum()
    .rename(columns={"cnt": "건수"})
)
severity_data = (
    analyzed.dropna(subset=["severity"])
    .groupby("severity")["cnt"].sum()
    .reindex(range(1, 6), fill_value=0)
    .rename_axis("심각도").reset_index(name="건수")
)

# ---- 요약 숫자 계산 ----
intent_total = intent_by_proto.groupby("의도")["건수"].sum().sort_values(ascending=False)
done_count = int(intent_total.sum())
total_sev_count = int(severity_data["건수"].sum())
avg_severity = (severity_data["심각도"] * severity_data["건수"]).sum() / total_sev_count if total_sev_count > 0 else 0
high_sev_count = int(severity_data.loc[severity_data["심각도"] >= 4, "건수"].sum())
high_ratio = (high_sev_count / total_sev_count * 100) if total_sev_count > 0 else 0

intent_order = list(intent_total.index)
intent_color_map = get_intent_colors(intent_order)

# ---- 상단 요약 카드 ----
c = st.columns(4)
kpi(c[0], "분석 완료", f"{done_count:,}건", "명령을 실행한 세션 수 기준")
kpi(c[1], "분석 대기", f"{pending_count:,}건", "아직 AI가 분석하지 않은 건")
kpi(c[2], "평균 심각도", f"{avg_severity:.1f} / 5", "분석 완료 세션 가중 평균")
kpi(c[3], "고위험(4~5) 비율", f"{high_ratio:.1f}%", f"고위험 세션 {high_sev_count:,}건")

NOTE_COUNT = "건수는 공격 패턴 수가 아니라 명령을 실행한 세션 수입니다."

# ---- 중단 3열 카드 가로·세로 크기 완전 일치 CSS ----
DONUT_H = 146
DN_LIST_H = 114
PROTO_H = 250
SEV_WRAP_H = 272

VIZ_CSS = f"""<style>
/* 3열 그래프 카드 행: 세 네모 박스(stVerticalBlockBorderWrapper) 외곽 높이·너비 100% 동일화 */
[data-testid="stHorizontalBlock"]:has(.ai-card-marker) > div {{
    display: flex !important;
    flex-direction: column !important;
}}
[data-testid="stHorizontalBlock"]:has(.ai-card-marker) > div > div,
[data-testid="stHorizontalBlock"]:has(.ai-card-marker) [data-testid="stVerticalBlockBorderWrapper"] {{
    flex: 1 1 auto !important;
    height: 100% !important;
    display: flex !important;
    flex-direction: column !important;
}}
[data-testid="stHorizontalBlock"]:has(.ai-card-marker) [data-testid="stVerticalBlockBorderWrapper"] > div {{
    flex: 1 1 auto !important;
    height: 100% !important;
    display: flex !important;
    flex-direction: column !important;
    justify-content: space-between !important;
}}
.ai-card-marker {{
    display: none;
}}

/* 1열 하단 3행 요약: 카드 하단 테두리와 여유 간격 확보 */
.ai-dn-list{{height:{DN_LIST_H}px;display:flex;flex-direction:column;justify-content:space-between;box-sizing:border-box;padding:2px 0 6px;}}
.ai-dn-item{{margin:0;}}
.ai-dn-row{{display:flex;align-items:center;gap:6px;font-size:12.5px;}}
.ai-dn-dot{{width:8px;height:8px;border-radius:50%;flex-shrink:0;}}
.ai-dn-name{{flex:1;font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;}}
.ai-dn-cnt{{opacity:.68;font-size:12px;font-variant-numeric:tabular-nums;white-space:nowrap;}}
.ai-dn-pct{{width:42px;text-align:right;font-weight:700;font-variant-numeric:tabular-nums;white-space:nowrap;}}
.ai-dn-track{{height:4px;border-radius:2px;background:rgba(128,128,128,.16);margin-top:3px;overflow:hidden;}}
.ai-dn-track div{{height:100%;border-radius:2px;}}

/* 3열 5단계 심각도 바: 좌·중 카드 본문 높이와 균형 맞춤 */
.ai-sv-wrap{{height:{SEV_WRAP_H}px;display:flex;flex-direction:column;justify-content:space-between;box-sizing:border-box;padding:4px 0 6px;}}
.ai-sv-row{{display:flex;align-items:center;gap:8px;padding:6px 0;border-bottom:1px solid rgba(128,128,128,.13);}}
.ai-sv-row:last-child{{border-bottom:none;}}
.ai-sv-badge{{width:64px;text-align:center;font-size:11px;font-weight:700;padding:1.5px 0;border-radius:999px;flex-shrink:0;}}
.ai-sv-track{{flex:1;height:6px;border-radius:3px;background:rgba(128,128,128,.15);overflow:hidden;}}
.ai-sv-track div{{height:100%;border-radius:3px;}}
.ai-sv-cnt{{width:64px;text-align:right;font-size:12px;opacity:.72;font-variant-numeric:tabular-nums;}}
.ai-sv-pct{{width:44px;text-align:right;font-size:12.5px;font-weight:700;font-variant-numeric:tabular-nums;}}

.ai-summary-note{{margin:16px 0 20px;font-size:13.5px;line-height:1.5;opacity:.78;word-break:keep-all;}}
</style>"""

st.markdown(VIZ_CSS, unsafe_allow_html=True)

# ================= 중단 3열 균등 배치: 의도 분포 / 프로토콜별 의도 비교 / 심각도 분포 =================
col_intent, col_proto, col_sev = st.columns(3, gap="medium")

# ---- 1열: 공격 의도 분포 (카드 테두리 + 도넛 + 하단 컴팩트 요약 바) ----
with col_intent:
    with st.container(border=True):
        st.markdown('<span class="ai-card-marker"></span>', unsafe_allow_html=True)
        panel("공격 의도 분포", help=NOTE_COUNT)
        if intent_total.empty or done_count == 0:
            st.info("표시할 공격 의도 데이터가 없습니다.")
        else:
            names = intent_order
            values = [int(intent_total[n]) for n in names]
            colors = [intent_color_map[n] for n in names]

            fig_donut = go.Figure(go.Pie(
                labels=names,
                values=values,
                hole=0.72,
                sort=False,
                direction="clockwise",
                marker=dict(colors=colors, line=dict(color="white", width=2)),
                textinfo="none",
                hovertemplate="%{label}<br>%{value:,}건 (%{percent})<extra></extra>",
            ))
            fig_donut.update_layout(
                showlegend=False,
                annotations=[
                    dict(text="분석 완료", x=0.5, y=0.59, showarrow=False, font=dict(size=11, color="#8A94A3")),
                    dict(text=f"<b>{done_count:,}</b>", x=0.5, y=0.43, showarrow=False, font=dict(size=19)),
                ],
            )
            show_chart(tidy(fig_donut, DONUT_H, t=2, b=2, l=2, r=2), use_container_width=True)

            rows_html = ""
            for name, value, color in zip(names, values, colors):
                pct = value / done_count * 100 if done_count > 0 else 0
                bar_w = max(pct, 1.5) if value > 0 else 0
                safe_name = html.escape(str(name))
                rows_html += (
                    '<div class="ai-dn-item">'
                    '<div class="ai-dn-row">'
                    f'<span class="ai-dn-dot" style="background:{color}"></span>'
                    f'<span class="ai-dn-name" title="{safe_name}">{safe_name}</span>'
                    f'<span class="ai-dn-cnt">{value:,}건</span>'
                    f'<span class="ai-dn-pct">{pct:.1f}%</span>'
                    '</div>'
                    f'<div class="ai-dn-track"><div style="width:{bar_w:.1f}%;background:{color}"></div></div>'
                    '</div>'
                )
            st.markdown(f'<div class="ai-dn-list">{rows_html}</div>', unsafe_allow_html=True)

# ---- 2열: 프로토콜별 공격 의도 비교 (카드 테두리 + SSH/Telnet 고유 색 + 세로 막대 차트) ----
with col_proto:
    with st.container(border=True):
        st.markdown('<span class="ai-card-marker"></span>', unsafe_allow_html=True)
        panel(
            "프로토콜별 공격 의도 비교",
            help="각 프로토콜 전체 세션 대비 의도별 비중(%)입니다. "
                 "Telnet 건수가 훨씬 많아 비율 기준으로 비교했으며, 막대에 마우스를 올리면 실제 건수가 표시됩니다.",
        )
        if intent_by_proto.empty:
            st.info("표시할 프로토콜별 의도 데이터가 없습니다.")
        else:
            piv = (
                intent_by_proto.pivot_table(index="의도", columns="프로토콜", values="건수", aggfunc="sum")
                .reindex(intent_order, fill_value=0)
            )
            x_display = [PROTO_X_LABELS.get(i, i) for i in intent_order]
            fig_proto = go.Figure()
            max_pct = 0.0
            for proto_name, bar_color in [("SSH", COLOR_SSH), ("Telnet", COLOR_TELNET)]:
                counts = piv[proto_name] if proto_name in piv.columns else pd.Series(0, index=intent_order)
                p_sum = float(counts.sum())
                pcts = [(float(counts[i]) / p_sum * 100) if p_sum > 0 else 0.0 for i in intent_order]
                hover_meta = [[i, int(counts[i])] for i in intent_order]
                if pcts:
                    max_pct = max(max_pct, max(pcts))

                fig_proto.add_trace(go.Bar(
                    x=x_display,
                    y=pcts,
                    name=proto_name,
                    marker_color=bar_color,
                    text=[f"{v:.1f}%" for v in pcts],
                    textposition="outside",
                    cliponaxis=False,
                    textfont=dict(size=10.5),
                    customdata=hover_meta,
                    hovertemplate=f"{proto_name} · %{{customdata[0]}}<br>%{{y:.1f}}% (%{{customdata[1]:,}}건)<extra></extra>",
                ))

            fig_proto.update_xaxes(
                categoryorder="array",
                categoryarray=x_display,
                tickangle=0,
                title=None,
                automargin=True,
            )
            fig_proto.update_yaxes(
                range=[0, max(max_pct, 10) * (1.30 if is_mobile() else 1.24)],
                showticklabels=False,
                showgrid=False,
                zeroline=True,
                zerolinecolor="rgba(128,128,128,0.22)",
                zerolinewidth=1,
                title=None,
            )
            fig_proto.update_layout(
                barmode="group",
                bargap=0.32,
                bargroupgap=0.10,
                legend=dict(title=None, orientation="h", x=1, xanchor="right", y=1.02, yanchor="bottom"),
            )
            show_chart(tidy(fig_proto, PROTO_H, t=24, b=34, l=8, r=8), use_container_width=True)

# ---- 3열: 심각도 분포 (카드 테두리 + 1~5단계 가로 등급 바) ----
with col_sev:
    with st.container(border=True):
        st.markdown('<span class="ai-card-marker"></span>', unsafe_allow_html=True)
        panel("심각도 분포 (1~5단계)", help=NOTE_COUNT + " 막대 길이는 최다 등급을 기준으로 한 상대 크기입니다.")
        max_sev_cnt = int(severity_data["건수"].max()) if not severity_data.empty else 0
        sev_rows_html = ""
        for _, row in severity_data.iterrows():
            sev = int(row["심각도"])
            cnt = int(row["건수"])
            label = SEVERITY_LABELS[sev]
            badge_bg, badge_fg = SEVERITY_BADGE_STYLE[sev]
            bar_color = SEVERITY_COLORS[sev]
            pct = (cnt / total_sev_count * 100) if total_sev_count > 0 else 0
            width = max(cnt / max_sev_cnt * 100, 1.8) if (max_sev_cnt > 0 and cnt > 0) else 0
            sev_rows_html += (
                '<div class="ai-sv-row">'
                f'<span class="ai-sv-badge" style="background:{badge_bg};color:{badge_fg}">{label}</span>'
                f'<div class="ai-sv-track"><div style="width:{width:.1f}%;background:{bar_color}"></div></div>'
                f'<span class="ai-sv-cnt">{cnt:,}건</span>'
                f'<span class="ai-sv-pct">{pct:.1f}%</span>'
                '</div>'
            )
        st.markdown(f'<div class="ai-sv-wrap">{sev_rows_html}</div>', unsafe_allow_html=True)

# ---- 한 줄 핵심 요약 (여백 확보 + HTML 렌더링) ----
if not intent_total.empty and done_count > 0:
    top_intent = html.escape(str(intent_total.index[0]))
    top_intent_pct = int(intent_total.iloc[0]) / done_count * 100
    proto_parts = []
    for proto_name in ("SSH", "Telnet"):
        sub = intent_by_proto[intent_by_proto["프로토콜"] == proto_name]
        if not sub.empty and sub["건수"].sum() > 0:
            best_row = sub.loc[sub["건수"].idxmax()]
            share = best_row["건수"] / sub["건수"].sum() * 100
            best_intent_esc = html.escape(str(best_row["의도"]))
            proto_parts.append(f"{proto_name}는 <b>{best_intent_esc}</b>({share:.1f}%)")
    mid_sev_count = int(severity_data.loc[severity_data["심각도"] == 3, "건수"].sum())
    mid_ratio = (mid_sev_count / total_sev_count * 100) if total_sev_count > 0 else 0
    summary_html = (
        f'<div class="ai-summary-note">'
        f'전체 분석 세션 중 <b>{top_intent}</b>이 <b>{top_intent_pct:.1f}%</b>를 차지하며, '
        + ", ".join(proto_parts)
        + f' 의도가 가장 두드러집니다. (3 보통 {mid_ratio:.1f}% · 고위험 4~5단계 {high_ratio:.1f}%)'
        f'</div>'
    )
    st.markdown(summary_html, unsafe_allow_html=True)

# ================= 하단: 대표 공격 패턴 사례 (2열 컴팩트 카드 그리드) =================
patterns = get_ai_patterns(max_rows=300)
valid_patterns = patterns[patterns["intent"].notna()].copy()
valid_patterns["의도"] = valid_patterns["intent"].map(format_intent)
valid_patterns["proto_list"] = valid_patterns["protocols"].map(parse_protocols)

case_head, case_f1, case_f2 = st.columns([2.1, 1.1, 0.8])
with case_head:
    panel("대표 공격 패턴 사례", help=(
        "같은 명령 묶음(cmd_hash)은 AI가 대표 1건만 분석해 전체 세션에 적용합니다. "
        "'전체 (의도별 대표)'에서는 봇넷가담 외 다른 의도와 프로토콜 사례도 함께 보이도록 균형 추출합니다."
    ))

available_intents = ["전체 (의도별 대표)"] + [
    i for i in intent_order if i in set(valid_patterns["의도"])
]
for i in valid_patterns["의도"].dropna().unique():
    if i not in available_intents:
        available_intents.append(i)

with case_f1:
    selected_intent = st.selectbox(
        "의도 필터",
        available_intents,
        label_visibility="collapsed",
        key="ai_case_intent",
    )

with case_f2:
    selected_proto = st.selectbox(
        "프로토콜 필터",
        ["전체 프로토콜", "SSH", "Telnet"],
        label_visibility="collapsed",
        key="ai_case_proto",
    )

filtered_patterns = valid_patterns.copy()
if selected_proto != "전체 프로토콜":
    target_p = selected_proto.lower()
    filtered_patterns = filtered_patterns[
        filtered_patterns["proto_list"].map(lambda ps: target_p in ps)
    ]

if selected_intent == "전체 (의도별 대표)":
    cases_df = select_diverse_cases(filtered_patterns, limit=6)
else:
    cases_df = (
        filtered_patterns[filtered_patterns["의도"] == selected_intent]
        .sort_values(["severity", "sessions"], ascending=False, kind="stable")
        .head(6)
    )

CASE_CSS = """<style>
.pt-grid{display:grid;grid-template-columns:repeat(2,1fr);gap:8px;margin-bottom:8px;}
.pt-card{border:1px solid rgba(128,128,128,.22);border-radius:8px;padding:8px 12px;transition:border-color .15s;}
.pt-card:hover{border-color:rgba(128,128,128,.45);}
.pt-top{display:flex;flex-wrap:wrap;align-items:center;gap:6px;margin-bottom:4px;}
.pt-sev{font-size:11px;font-weight:700;padding:1px 8px;border-radius:999px;white-space:nowrap;}
.pt-intent{font-size:11.5px;font-weight:600;padding:1px 8px;border-radius:999px;background:rgba(128,128,128,.13);white-space:nowrap;}
.pt-proto{font-size:11px;font-weight:600;display:inline-flex;align-items:center;gap:4px;padding:1px 7px;border-radius:999px;border:1px solid rgba(128,128,128,.22);white-space:nowrap;}
.pt-dot{width:7px;height:7px;border-radius:50%;display:inline-block;}
.pt-meta{margin-left:auto;font-size:11.5px;opacity:.7;font-variant-numeric:tabular-nums;white-space:nowrap;}
.pt-summary{font-size:13px;line-height:1.42;word-break:keep-all;}
@media (max-width:900px){.pt-grid{grid-template-columns:1fr;}}
</style>"""

if cases_df.empty:
    st.info("선택한 조건에 해당하는 공격 패턴 사례가 없습니다.")
else:
    cards_html = []
    for _, row in cases_df.iterrows():
        sev = int(row["severity"]) if pd.notna(row["severity"]) else 1
        sev_label = SEVERITY_LABELS.get(sev, f"{sev}")
        bg, fg = SEVERITY_BADGE_STYLE.get(sev, ("#E5E7EB", "#111827"))

        proto_badges = []
        for p in row["proto_list"]:
            if p == "ssh":
                proto_badges.append(f'<span class="pt-proto"><i class="pt-dot" style="background:{COLOR_SSH}"></i>SSH</span>')
            elif p == "telnet":
                proto_badges.append(f'<span class="pt-proto"><i class="pt-dot" style="background:{COLOR_TELNET}"></i>Telnet</span>')
            else:
                proto_badges.append(f'<span class="pt-proto">{html.escape(p.upper())}</span>')

        full_hash = html.escape(str(row["cmd_hash"])) if pd.notna(row["cmd_hash"]) else "-"
        short_hash = full_hash[:6] + "…" if len(full_hash) > 6 else full_hash
        intent_str = html.escape(str(row["의도"]))
        summary_str = html.escape(str(row["summary"])) if pd.notna(row["summary"]) else "요약 없음"
        sessions_cnt = int(row["sessions"]) if pd.notna(row["sessions"]) else 0

        cards_html.append(
            '<div class="pt-card">'
            '<div class="pt-top">'
            f'<span class="pt-sev" style="background:{bg};color:{fg}">심각도 {sev_label}</span>'
            f'<span class="pt-intent">{intent_str}</span>'
            f'{"".join(proto_badges)}'
            f'<span class="pt-meta" title="패턴 ID: {full_hash}">세션 <b>{sessions_cnt:,}건</b> · <code>{short_hash}</code></span>'
            '</div>'
            f'<div class="pt-summary">{summary_str}</div>'
            '</div>'
        )

    st.markdown(CASE_CSS + f'<div class="pt-grid">{"".join(cards_html)}</div>', unsafe_allow_html=True)
