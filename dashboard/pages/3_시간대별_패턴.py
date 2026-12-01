import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from data import get_time_patterns, get_overview, show_chart
from ui import setup_page, kpi, panel, tidy
from ui import COLOR_NORMAL, COLOR_PEAK   # 팀 공통 색상은 ui.py에서 관리

# 이 페이지에는 프로토콜 구분이 없어서, SSH·Telnet 색(파랑·청록)은 쓰지 않습니다
COLOR_BASE = COLOR_NORMAL      # 일반 막대 = 회색
COLOR_WEEKDAY = "#5B7089"      # 평일 = 짙은 회청색
COLOR_WEEKEND = "#B07D56"      # 주말 = 모카 (비밀번호 유형 막대와 같은 계열)
COLOR_BUCKET = "#5B7089"       # 시간대 구간 막대 = 짙은 회청색

setup_page("⏰ 시간대별 패턴",
           "DB 집계 기준 (수집 전체 기간) · 한국 시간(KST) · 공격 수 = 허니팟에 기록된 접속(세션) 수")

days = ["월", "화", "수", "목", "금", "토", "일"]
hours = list(range(24))

# ---- DB 데이터 연동 및 전처리 ----
raw_df = get_time_patterns()
use_mock = True

if not raw_df.empty:
    try:
        day_map = {
            'monday': '월', 'tuesday': '화', 'wednesday': '수', 'thursday': '목', 'friday': '금', 'saturday': '토', 'sunday': '일',
            'mon': '월', 'tue': '화', 'wed': '수', 'thu': '목', 'fri': '금', 'sat': '토', 'sun': '일',
            '0': '월', '1': '화', '2': '수', '3': '목', '4': '금', '5': '토', '6': '일',
            0: '월', 1: '화', 2: '수', 3: '목', 4: '금', 5: '토', 6: '일',
            '월': '월', '화': '화', '수': '수', '목': '목', '금': '금', '토': '토', '일': '일'
        }
        col_day = [c for c in raw_df.columns if 'day' in c.lower() or '요일' in c][0]
        col_hour = [c for c in raw_df.columns if 'hour' in c.lower() or '시간' in c][0]
        col_val = [c for c in raw_df.columns if 'attempt' in c.lower() or 'count' in c.lower() or '시도' in c or '수' in c][0]

        temp_df = raw_df.copy()
        temp_df['clean_day'] = temp_df[col_day].astype(str).str.strip().str.lower()
        temp_df['mapped_day'] = temp_df['clean_day'].map(day_map).fillna(temp_df[col_day])

        pivot = temp_df.pivot_table(index='mapped_day', columns=col_hour, values=col_val, fill_value=0)
        heatmap_data = pivot.reindex(index=days, columns=hours, fill_value=0)
        use_mock = False
    except Exception as e:
        print(f"Time pattern pivot error: {e}")
        use_mock = True

if use_mock:
    st.info("표시할 시간대 데이터가 없습니다.")
    st.stop()

# ---- 수집 기간 안의 평일·주말 날짜 수 (KST 기준, 첫날·마지막 날은 수집한 시간만큼만) ----
ov = get_overview()
first_kst, last_kst = pd.to_datetime(ov[["first_ts", "last_ts"]].iloc[0], utc=True, format="mixed").dt.tz_convert("Asia/Seoul")
period = pd.date_range(first_kst.date(), last_kst.date(), freq="D")
day_frac = pd.Series(1.0, index=period)
day_frac.iloc[0] -= (first_kst - first_kst.normalize()) / pd.Timedelta(days=1)
day_frac.iloc[-1] -= (last_kst.normalize() + pd.Timedelta(days=1) - last_kst) / pd.Timedelta(days=1)
n_days = day_frac.sum()
n_weekday = day_frac[period.day_of_week < 5].sum()
n_weekend = day_frac[period.day_of_week >= 5].sum()
dow_days = day_frac.groupby(period.day_of_week).sum().reindex(range(7), fill_value=0).set_axis(days)

# ---- 요약 숫자 계산 ----
hour_total = heatmap_data.sum(axis=0)
day_total = heatmap_data.sum(axis=1)
day_avg = day_total / dow_days
peak_hour = int(hour_total.idxmax())
low_hour = int(hour_total.idxmin())
peak_day = day_avg.idxmax()
low_day = day_avg.idxmin()
weekday_avg = int(day_total[days[:5]].sum() / n_weekday) if n_weekday > 0 else 0
weekend_avg = int(day_total[days[5:]].sum() / n_weekend) if n_weekend > 0 else 0
weekend_change = (weekend_avg / weekday_avg - 1) * 100 if weekday_avg > 0 else 0

# 하루 평균을 어떻게 구했는지 설명 (? 아이콘에 표시)
NOTE_AVG = (f"수집 기간 {n_days:.1f}일(평일 {n_weekday:.1f}일, 주말 {n_weekend:.1f}일)의 합계를 "
            "각각의 날짜 수로 나눈 하루 평균입니다. 첫날과 마지막 날은 수집한 시간만큼만 셉니다.")

c = st.columns(4)
kpi(c[0], "공격이 가장 많은 시간", f"{peak_hour}시", f"{int(hour_total.max()):,}건 (수집 기간 합계)")
kpi(c[1], "공격이 가장 많은 요일", f"{peak_day}요일", f"{round(day_avg.max()):,}건 (하루 평균)")
kpi(c[2], "평일 하루 평균", f"{weekday_avg:,}건", f"평일 {n_weekday:.1f}일 기준")
kpi(c[3], "주말 하루 평균", f"{weekend_avg:,}건", f"평일 대비 {weekend_change:+.0f}% · 주말 {n_weekend:.1f}일 기준")

CHART_H = 175   # 차트 한 개의 높이. 화면에 스크롤이 생기면 줄이고, 아래가 비면 키우세요

# 범례를 차트 오른쪽 위에 가로로 놓는 공통 설정
LEGEND_TOP = dict(title=None, orientation="h", x=1, xanchor="right", y=1, yanchor="bottom")

# ================= 윗줄: 시간대별 / 요일별 =================
top_left, top_right = st.columns(2)

with top_left:
    panel("시간대별 공격 수 · 평균 대비",
          help="가운데 선이 24개 시간대의 평균입니다. 위로 올라간 막대는 평균보다 공격이 많은 시간, "
               "아래로 내려간 막대는 적은 시간이고, 빨간 막대가 가장 많은 시간입니다. "
               "막대에 마우스를 올리면 실제 건수(수집 기간 합계)가 나옵니다.")
    # 값들이 서로 비슷해서 건수 그대로 그리면 차이가 안 보임 → 평균과의 차이(%)로 그림
    hour_mean = hour_total.mean()
    hour_dev = (hour_total / hour_mean - 1) * 100 if hour_mean > 0 else hour_total * 0   # 평균 대비 증감(%)
    COLOR_ABOVE = "#5B7089"   # 평균보다 많은 시간 = 짙은 회청색
    COLOR_BELOW = "#C5CED8"   # 평균보다 적은 시간 = 옅은 회색
    bar_colors = [
        COLOR_PEAK if hr == peak_hour else (COLOR_ABOVE if hour_dev[hr] >= 0 else COLOR_BELOW)
        for hr in hours
    ]
    # 가장 많은 시간과 가장 적은 시간에만 숫자 표시
    bar_text = [f"{hour_dev[hr]:+.0f}%" if hr in (peak_hour, low_hour) else "" for hr in hours]

    fig_bar = go.Figure(go.Bar(
        x=hours, y=hour_dev.values, marker_color=bar_colors,
        text=bar_text, textposition="outside", cliponaxis=False, textfont=dict(size=12),
        constraintext="none",          # 글자를 막대 폭에 맞춰 줄이지 않음 (안 그러면 숫자가 깨알처럼 작아짐)
        customdata=hour_total.values,
        hovertemplate="%{x}시<br>%{customdata:,}건 (평균 대비 %{y:+.0f}%)<extra></extra>",
    ))
    # 세로 눈금: 위아래 같은 폭으로 잡고, 0 자리에는 '평균'이라고 표시
    lim = max(10, int(-(-hour_dev.abs().max() // 10) * 10))        # 10 단위로 올림 (예: 31 → 40)
    fig_bar.update_xaxes(dtick=1, title=None, range=[-0.5, 23.5])
    fig_bar.update_yaxes(
        title=None, range=[-lim * 1.25, lim * 1.25],
        tickvals=[-lim, -lim / 2, 0, lim / 2, lim],
        ticktext=[f"-{lim}%", f"-{lim // 2}%", "평균", f"+{lim // 2}%", f"+{lim}%"],
        zeroline=True, zerolinecolor="#898781", zerolinewidth=1,
    )
    fig_bar.update_layout(showlegend=False)
    show_chart(tidy(fig_bar, CHART_H, t=8), use_container_width=True)

    st.caption(f"최다 **{peak_hour}시** {int(hour_total.max()):,}건 (평균 대비 {hour_dev[peak_hour]:+.0f}%) · "
               f"최소 **{low_hour}시** {int(hour_total.min()):,}건 ({hour_dev[low_hour]:+.0f}%)")

with top_right:
    panel("요일별 공격 수 · 하루 평균", help="빨간 막대가 공격이 가장 많은 요일입니다. " + NOTE_AVG)
    day_df = pd.DataFrame({"요일": days, "공격 수": day_avg.round().values})
    day_colors = [COLOR_PEAK if d == peak_day else COLOR_BASE for d in days]
    fig_day = px.bar(day_df, x="요일", y="공격 수")
    # 막대 위 숫자를 21.687k 대신 21,687 형태로 표시
    fig_day.update_traces(marker_color=day_colors, texttemplate="%{y:,.0f}",
                          textposition="outside", cliponaxis=False)
    fig_day.update_xaxes(title=None)
    fig_day.update_yaxes(title=None, range=[0, day_avg.max() * 1.15])
    show_chart(tidy(fig_day, CHART_H, t=18), use_container_width=True)
    st.caption(f"최다 **{peak_day}요일** (하루 평균 {round(day_avg.max()):,}건) · "
               f"최소 **{low_day}요일** (하루 평균 {round(day_avg.min()):,}건)")

# ================= 아랫줄: 평일 vs 주말 / 구간별 비중 =================
bot_left, bot_right = st.columns(2)

with bot_left:
    panel("평일 vs 주말 시간대 패턴 · 하루 평균",
          help=f"평일 {n_weekday:.1f}일, 주말 {n_weekend:.1f}일로 나눈 시간대별 하루 평균으로 비교했습니다.")
    weekday_hourly = heatmap_data.loc[days[:5]].sum(axis=0) / max(n_weekday, 1)
    weekend_hourly = heatmap_data.loc[days[5:]].sum(axis=0) / max(n_weekend, 1)
    compare_df = pd.DataFrame({
        "시간": hours * 2,
        "구분": ["평일"] * 24 + ["주말"] * 24,
        "공격 수": list(weekday_hourly.values) + list(weekend_hourly.values)
    })
    fig_cmp = px.line(compare_df, x="시간", y="공격 수", color="구분",
                      color_discrete_map={"평일": COLOR_WEEKDAY, "주말": COLOR_WEEKEND}, markers=True)
    fig_cmp.update_traces(line=dict(width=2), marker=dict(size=5))
    fig_cmp.update_traces(selector=dict(name="주말"), line=dict(dash="dash"))
    fig_cmp.update_xaxes(dtick=1, title=None, range=[-0.5, 23.5])
    fig_cmp.update_yaxes(title=None)
    fig_cmp.update_layout(legend=LEGEND_TOP)
    show_chart(tidy(fig_cmp, CHART_H, t=24), use_container_width=True)

    wd_peak = int(weekday_hourly.idxmax())
    we_peak = int(weekend_hourly.idxmax())
    if wd_peak == we_peak:
        st.caption(f"평일과 주말 모두 **{wd_peak}시**에 공격이 가장 많습니다.")
    else:
        st.caption(f"평일은 **{wd_peak}시**, 주말은 **{we_peak}시**에 공격이 가장 많습니다.")

with bot_right:
    panel("시간대 구간별 공격 비중",
          help="하루를 6시간씩 네 구간으로 나눈 비중입니다. 막대 길이는 0%부터 같은 눈금으로 그려서, "
               "막대 길이의 차이가 곧 비중의 차이입니다.")
    BUCKETS = {
        "새벽 (0~5시)": range(0, 6),
        "오전 (6~11시)": range(6, 12),
        "오후 (12~17시)": range(12, 18),
        "저녁·밤 (18~23시)": range(18, 24),
    }
    bucket_df = pd.DataFrame({
        "구간": list(BUCKETS.keys()),
        "공격 수": [int(hour_total.loc[list(r)].sum()) for r in BUCKETS.values()]
    })
    total_sum = bucket_df["공격 수"].sum()
    bucket_df["비율"] = (bucket_df["공격 수"] / total_sum * 100) if total_sum > 0 else 0

    top_i = bucket_df["공격 수"].idxmax()
    low_i = bucket_df["공격 수"].idxmin()
    top_name = bucket_df.loc[top_i, "구간"]
    low_name = bucket_df.loc[low_i, "구간"]
    top_pct = bucket_df.loc[top_i, "비율"]
    low_pct = bucket_df.loc[low_i, "비율"]

    # 막대 눈금: 막대 칸 전체 = 40% (어느 구간이 40%를 넘으면 그 값에 맞춤)
    scale = max(40.0, float(bucket_df["비율"].max()))
    rows_html = ""
    for _, row in bucket_df.iterrows():
        width = row["비율"] / scale * 100 if scale > 0 else 0
        rows_html += (
            '<div class="bk-item"><div class="bk-row">'
            f'<span class="bk-name">{row["구간"]}</span>'
            f'<span class="bk-cnt">{row["공격 수"]:,}건</span>'
            f'<span class="bk-pct">{row["비율"]:.1f}%</span>'
            '</div>'
            f'<div class="bk-track"><div style="width:{width:.1f}%;background:{COLOR_BUCKET}"></div></div>'
            '</div>'
        )
    st.markdown(
        """<style>
        .bk-item{padding:4px 2px 6px;border-bottom:1px solid rgba(128,128,128,.15);}
        .bk-row{display:flex;align-items:center;gap:10px;font-size:14px;}
        .bk-name{flex:1;}
        .bk-cnt{opacity:.7;font-variant-numeric:tabular-nums;}
        .bk-pct{width:54px;text-align:right;font-weight:700;font-variant-numeric:tabular-nums;}
        .bk-track{height:5px;border-radius:3px;background:rgba(128,128,128,.15);margin-top:4px;overflow:hidden;}
        .bk-track div{height:100%;border-radius:3px;}
        </style>""" + rows_html + '<div style="height:10px"></div>',
        unsafe_allow_html=True,
    )

    gap = top_pct - low_pct
    if gap < 5:
        st.caption(f"구간별 비중이 {low_pct:.1f}~{top_pct:.1f}%로, 하루 종일 고르게 들어옵니다 (최대·최소 차이 {gap:.1f}%p).")
    else:
        st.caption(f"최다 **{top_name}** ({top_pct:.1f}%) · 최소 **{low_name}** ({low_pct:.1f}%) · 차이 {gap:.1f}%p")
