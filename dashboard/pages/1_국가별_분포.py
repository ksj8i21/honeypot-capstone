import html
import streamlit as st
import pandas as pd
import plotly.express as px
from data import get_country_distribution, COUNTRY_INFO, show_chart
from ui import setup_page, panel, kpi, tidy

setup_page("🌍 국가별 분포", "DB 집계 기준 (수집 전체 기간) · 공격 국가 현황")

TOP_N = 10   # 순위 목록에 보여줄 국가 수

# 지도에 모든 국가를 칠하려면 2글자 국가 코드(FR)를 3글자 코드(FRA)로 바꿔야 합니다.
# "2글자 코드": "3글자 코드|한국어 이름" 형태의 변환표 (ISO 3166-1 표준 전체)
ISO_TABLE = {
    "AD": "AND|안도라", "AE": "ARE|아랍에미리트", "AF": "AFG|아프가니스탄", "AG": "ATG|앤티가 바부다",
    "AI": "AIA|앵귈라", "AL": "ALB|알바니아", "AM": "ARM|아르메니아", "AO": "AGO|앙골라",
    "AQ": "ATA|남극 대륙", "AR": "ARG|아르헨티나", "AS": "ASM|아메리칸 사모아", "AT": "AUT|오스트리아",
    "AU": "AUS|오스트레일리아", "AW": "ABW|아루바", "AX": "ALA|올란드 제도", "AZ": "AZE|아제르바이잔",
    "BA": "BIH|보스니아 헤르체고비나", "BB": "BRB|바베이도스", "BD": "BGD|방글라데시", "BE": "BEL|벨기에",
    "BF": "BFA|부르키나파소", "BG": "BGR|불가리아", "BH": "BHR|바레인", "BI": "BDI|부룬디",
    "BJ": "BEN|베냉", "BL": "BLM|생바르텔레미", "BM": "BMU|버뮤다", "BN": "BRN|브루나이",
    "BO": "BOL|볼리비아", "BQ": "BES|네덜란드령 카리브", "BR": "BRA|브라질", "BS": "BHS|바하마",
    "BT": "BTN|부탄", "BV": "BVT|부베섬", "BW": "BWA|보츠와나", "BY": "BLR|벨라루스",
    "BZ": "BLZ|벨리즈", "CA": "CAN|캐나다", "CC": "CCK|코코스 제도", "CD": "COD|콩고민주공화국",
    "CF": "CAF|중앙 아프리카 공화국", "CG": "COG|콩고", "CH": "CHE|스위스", "CI": "CIV|코트디부아르",
    "CK": "COK|쿡 제도", "CL": "CHL|칠레", "CM": "CMR|카메룬", "CN": "CHN|중국",
    "CO": "COL|콜롬비아", "CR": "CRI|코스타리카", "CU": "CUB|쿠바", "CV": "CPV|카보베르데",
    "CW": "CUW|퀴라소", "CX": "CXR|크리스마스섬", "CY": "CYP|키프로스", "CZ": "CZE|체코",
    "DE": "DEU|독일", "DJ": "DJI|지부티", "DK": "DNK|덴마크", "DM": "DMA|도미니카",
    "DO": "DOM|도미니카 공화국", "DZ": "DZA|알제리", "EC": "ECU|에콰도르", "EE": "EST|에스토니아",
    "EG": "EGY|이집트", "EH": "ESH|서사하라", "ER": "ERI|에리트리아", "ES": "ESP|스페인",
    "ET": "ETH|에티오피아", "FI": "FIN|핀란드", "FJ": "FJI|피지", "FK": "FLK|포클랜드 제도",
    "FM": "FSM|미크로네시아", "FO": "FRO|페로 제도", "FR": "FRA|프랑스", "GA": "GAB|가봉",
    "GB": "GBR|영국", "GD": "GRD|그레나다", "GE": "GEO|조지아", "GF": "GUF|프랑스령 기아나",
    "GG": "GGY|건지", "GH": "GHA|가나", "GI": "GIB|지브롤터", "GL": "GRL|그린란드",
    "GM": "GMB|감비아", "GN": "GIN|기니", "GP": "GLP|과들루프", "GQ": "GNQ|적도 기니",
    "GR": "GRC|그리스", "GS": "SGS|사우스조지아 사우스샌드위치 제도", "GT": "GTM|과테말라", "GU": "GUM|괌",
    "GW": "GNB|기니비사우", "GY": "GUY|가이아나", "HK": "HKG|홍콩", "HM": "HMD|허드 맥도널드 제도",
    "HN": "HND|온두라스", "HR": "HRV|크로아티아", "HT": "HTI|아이티", "HU": "HUN|헝가리",
    "ID": "IDN|인도네시아", "IE": "IRL|아일랜드", "IL": "ISR|이스라엘", "IM": "IMN|맨섬",
    "IN": "IND|인도", "IO": "IOT|영국령 인도양 지역", "IQ": "IRQ|이라크", "IR": "IRN|이란",
    "IS": "ISL|아이슬란드", "IT": "ITA|이탈리아", "JE": "JEY|저지", "JM": "JAM|자메이카",
    "JO": "JOR|요르단", "JP": "JPN|일본", "KE": "KEN|케냐", "KG": "KGZ|키르기스스탄",
    "KH": "KHM|캄보디아", "KI": "KIR|키리바시", "KM": "COM|코모로", "KN": "KNA|세인트키츠 네비스",
    "KP": "PRK|북한", "KR": "KOR|대한민국", "KW": "KWT|쿠웨이트", "KY": "CYM|케이맨 제도",
    "KZ": "KAZ|카자흐스탄", "LA": "LAO|라오스", "LB": "LBN|레바논", "LC": "LCA|세인트루시아",
    "LI": "LIE|리히텐슈타인", "LK": "LKA|스리랑카", "LR": "LBR|라이베리아", "LS": "LSO|레소토",
    "LT": "LTU|리투아니아", "LU": "LUX|룩셈부르크", "LV": "LVA|라트비아", "LY": "LBY|리비아",
    "MA": "MAR|모로코", "MC": "MCO|모나코", "MD": "MDA|몰도바", "ME": "MNE|몬테네그로",
    "MF": "MAF|생마르탱", "MG": "MDG|마다가스카르", "MH": "MHL|마셜 제도", "MK": "MKD|북마케도니아",
    "ML": "MLI|말리", "MM": "MMR|미얀마", "MN": "MNG|몽골", "MO": "MAC|마카오",
    "MP": "MNP|북마리아나제도", "MQ": "MTQ|마르티니크", "MR": "MRT|모리타니", "MS": "MSR|몬트세라트",
    "MT": "MLT|몰타", "MU": "MUS|모리셔스", "MV": "MDV|몰디브", "MW": "MWI|말라위",
    "MX": "MEX|멕시코", "MY": "MYS|말레이시아", "MZ": "MOZ|모잠비크", "NA": "NAM|나미비아",
    "NC": "NCL|뉴칼레도니아", "NE": "NER|니제르", "NF": "NFK|노퍽섬", "NG": "NGA|나이지리아",
    "NI": "NIC|니카라과", "NL": "NLD|네덜란드", "NO": "NOR|노르웨이", "NP": "NPL|네팔",
    "NR": "NRU|나우루", "NU": "NIU|니우에", "NZ": "NZL|뉴질랜드", "OM": "OMN|오만",
    "PA": "PAN|파나마", "PE": "PER|페루", "PF": "PYF|프랑스령 폴리네시아", "PG": "PNG|파푸아뉴기니",
    "PH": "PHL|필리핀", "PK": "PAK|파키스탄", "PL": "POL|폴란드", "PM": "SPM|생피에르 미클롱",
    "PN": "PCN|핏케언 제도", "PR": "PRI|푸에르토리코", "PS": "PSE|팔레스타인", "PT": "PRT|포르투갈",
    "PW": "PLW|팔라우", "PY": "PRY|파라과이", "QA": "QAT|카타르", "RE": "REU|레위니옹",
    "RO": "ROU|루마니아", "RS": "SRB|세르비아", "RU": "RUS|러시아", "RW": "RWA|르완다",
    "SA": "SAU|사우디아라비아", "SB": "SLB|솔로몬 제도", "SC": "SYC|세이셸", "SD": "SDN|수단",
    "SE": "SWE|스웨덴", "SG": "SGP|싱가포르", "SH": "SHN|세인트헬레나", "SI": "SVN|슬로베니아",
    "SJ": "SJM|스발바르제도-얀마웬섬", "SK": "SVK|슬로바키아", "SL": "SLE|시에라리온", "SM": "SMR|산마리노",
    "SN": "SEN|세네갈", "SO": "SOM|소말리아", "SR": "SUR|수리남", "SS": "SSD|남수단",
    "ST": "STP|상투메 프린시페", "SV": "SLV|엘살바도르", "SX": "SXM|신트마르턴", "SY": "SYR|시리아",
    "SZ": "SWZ|에스와티니", "TC": "TCA|터크스 케이커스 제도", "TD": "TCD|차드", "TF": "ATF|프랑스령 남방 지역",
    "TG": "TGO|토고", "TH": "THA|태국", "TJ": "TJK|타지키스탄", "TK": "TKL|토켈라우",
    "TL": "TLS|동티모르", "TM": "TKM|투르크메니스탄", "TN": "TUN|튀니지", "TO": "TON|통가",
    "TR": "TUR|튀르키예", "TT": "TTO|트리니다드 토바고", "TV": "TUV|투발루", "TW": "TWN|대만",
    "TZ": "TZA|탄자니아", "UA": "UKR|우크라이나", "UG": "UGA|우간다", "UM": "UMI|미국령 해외 제도",
    "US": "USA|미국", "UY": "URY|우루과이", "UZ": "UZB|우즈베키스탄", "VA": "VAT|바티칸 시국",
    "VC": "VCT|세인트빈센트그레나딘", "VE": "VEN|베네수엘라", "VG": "VGB|영국령 버진아일랜드", "VI": "VIR|미국령 버진아일랜드",
    "VN": "VNM|베트남", "VU": "VUT|바누아투", "WF": "WLF|왈리스-푸투나 제도", "WS": "WSM|사모아",
    "YE": "YEM|예멘", "YT": "MYT|마요트", "ZA": "ZAF|남아프리카", "ZM": "ZMB|잠비아",
    "ZW": "ZWE|짐바브웨",
}

# 붉은 계열 색 단계 (적음 → 많음). 순위 막대와 지도가 같은 색을 씁니다
RED_SCALE = ["#FBE3DD", "#E46A5A", "#8E1B1B"]


def red_for(ratio):
    """0~1 사이 비율을 RED_SCALE 위의 색(#RRGGBB)으로 바꿉니다 (지도 색과 같은 계산)"""
    ratio = max(0.0, min(1.0, float(ratio)))
    pos = ratio * (len(RED_SCALE) - 1)
    i = min(int(pos), len(RED_SCALE) - 2)
    t = pos - i
    a, b = RED_SCALE[i], RED_SCALE[i + 1]
    mix = [round(int(a[k:k + 2], 16) * (1 - t) + int(b[k:k + 2], 16) * t) for k in (1, 3, 5)]
    return "#{:02X}{:02X}{:02X}".format(*mix)


# ---- DB 데이터 연동 및 전처리 ----
raw_df = get_country_distribution()

country_all = pd.DataFrame()
unknown_cnt = 0

if not raw_df.empty:
    try:
        temp_df = raw_df.copy()
        temp_df['norm_attempts'] = pd.to_numeric(temp_df['attempts'], errors='coerce').fillna(0).astype(int)
        known = temp_df['country_code'].notna()
        unknown_cnt = int(temp_df.loc[~known, 'norm_attempts'].sum())

        rows_all = []
        for _, row in temp_df[known].iterrows():
            code = str(row['country_code']).strip().upper()
            alpha3, _, kr_std = ISO_TABLE.get(code, "|").partition("|")   # "FRA|프랑스" → FRA, 프랑스
            info = COUNTRY_INFO.get(code, {})
            en_name = row['country'] if pd.notna(row['country']) else code
            rows_all.append({
                "국가": info.get("kr") or kr_std or en_name,          # 팀이 정한 한국어 이름 → 표준 한국어 이름 → 영어 이름
                "iso_alpha": info.get("alpha") or alpha3 or None,     # 지도용 3글자 코드
                "iso2": code.lower(),                                 # 국기 그림용 2글자 코드
                "공격 수": int(row['norm_attempts']),
            })
        country_all = pd.DataFrame(rows_all)
        if not country_all.empty:
            # 같은 국가가 여러 줄이면 합치고, 많은 순서로 정렬
            country_all = (
                country_all.groupby(["iso2", "국가"], as_index=False, dropna=False)
                .agg({"iso_alpha": "first", "공격 수": "sum"})
                .sort_values("공격 수", ascending=False)
                .reset_index(drop=True)
            )
            country_all = country_all[country_all["공격 수"] > 0]
    except Exception as e:
        print(f"Country distribution parse error: {e}")

if country_all.empty:
    st.info("표시할 국가 데이터가 없습니다.")
    st.stop()

total_known = int(country_all["공격 수"].sum())      # 국가가 확인된 세션 전체
max_attempts = int(country_all["공격 수"].max())
n_countries = len(country_all)
top_df = country_all.head(TOP_N)
top3 = country_all.head(3)
top3_share = top3["공격 수"].sum() / total_known * 100 if total_known > 0 else 0

# ---- 순위 목록(왼쪽)에 쓰는 HTML: 한 줄 = 순위 · 국기 · 이름 · 건수 · 비율 + 얇은 막대 ----
RANK_CSS = """<style>
.rank-item{padding:7px 4px 8px;border-bottom:1px solid rgba(128,128,128,.15);}
.rank-row{display:flex;align-items:center;gap:10px;font-size:14px;}
.rank-badge{width:24px;text-align:center;font-size:16px;}
.rank-num{display:inline-block;width:20px;height:20px;line-height:20px;border-radius:50%;background:#C5CCD6;color:#fff;font-size:11px;font-weight:600;text-align:center;}
.rank-flag{width:24px;height:auto;border-radius:2px;box-shadow:0 0 0 1px rgba(128,128,128,.3);}
.rank-name{flex:1;}
.rank-count{opacity:.7;font-variant-numeric:tabular-nums;}
.rank-pct{width:54px;text-align:right;font-weight:700;font-variant-numeric:tabular-nums;}
.rank-track{height:5px;border-radius:3px;background:rgba(128,128,128,.15);margin-top:6px;overflow:hidden;}
.rank-track div{height:100%;border-radius:3px;}
</style>"""

MEDALS = {1: "🥇", 2: "🥈", 3: "🥉"}

rows = []
for rank, (_, row) in enumerate(top_df.iterrows(), start=1):
    badge = MEDALS.get(rank, f'<span class="rank-num">{rank}</span>')
    iso2 = html.escape(row["iso2"])
    pct = row["공격 수"] / total_known * 100 if total_known > 0 else 0
    width = row["공격 수"] / max_attempts * 100 if max_attempts > 0 else 0     # 1위 막대를 100%로
    color = red_for(row["공격 수"] / max_attempts if max_attempts > 0 else 0)
    rows.append(
        '<div class="rank-item">'
        '<div class="rank-row">'
        f'<span class="rank-badge">{badge}</span>'
        f'<img class="rank-flag" src="https://flagcdn.com/w40/{iso2}.png" alt="{iso2.upper()}">'
        f'<span class="rank-name">{html.escape(str(row["국가"]))}</span>'
        f'<span class="rank-count">{row["공격 수"]:,}건</span>'
        f'<span class="rank-pct">{pct:.1f}%</span>'
        '</div>'
        f'<div class="rank-track"><div style="width:{width:.1f}%;background:{color}"></div></div>'
        '</div>'
    )

# ---- 2열 배치: 왼쪽(순위 목록) / 오른쪽(지도 + 요약 카드) ----
col_rank, col_map = st.columns([1, 1.35])

with col_rank:
    panel(f"공격 국가 순위 TOP {len(top_df)}",
          help="비율은 국가가 확인된 세션 전체 중에서 차지하는 비중이고, 막대 길이는 1위 국가를 기준으로 한 상대 크기입니다.")
    st.markdown(RANK_CSS + "".join(rows) + '<div style="height:14px"></div>', unsafe_allow_html=True)

with col_map:
    panel("세계 지도", help="공격이 들어온 모든 국가를 칠했습니다. 색이 진할수록 공격 수가 많습니다.")
    map_df = country_all.dropna(subset=["iso_alpha"])
    fig_map = px.choropleth(
        map_df,
        locations="iso_alpha",
        color="공격 수",
        hover_name="국가",
        color_continuous_scale=RED_SCALE,
        range_color=[0, max_attempts],
        projection="natural earth",
    )
    fig_map.update_traces(hovertemplate="%{hovertext}<br>%{z:,}건<extra></extra>",
                          marker_line_color="white", marker_line_width=0.5)
    fig_map.update_coloraxes(showscale=False)
    # 테두리 선은 숨기고, 남극을 잘라 내 지도가 칸을 더 꽉 채우게 함
    fig_map.update_geos(showframe=False, showcoastlines=False,
                        showcountries=True, countrycolor="#D5D9DE",
                        showland=True, landcolor="#F1F3F5",
                        lataxis_range=[-58, 85])
    show_chart(tidy(fig_map, 340, t=0, b=0, l=0, r=0), movable=True, use_container_width=True)

    c = st.columns(3)
    kpi(c[0], "공격 국가 수", f"{n_countries:,}개국", "국가가 확인된 세션 기준")
    kpi(c[1], "상위 3개국 비중", f"{top3_share:.1f}%", html.escape(" · ".join(str(n) for n in top3["국가"])))
    kpi(c[2], "위치 미확인 세션", f"{unknown_cnt:,}건", "순위와 지도에서 제외")
