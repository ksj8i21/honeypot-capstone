import hmac
import html
import re
import time

import pandas as pd
import streamlit as st

import alert
import data
from data import get_overview, get_threat_mix, get_threats_since
from ui import kpi, panel, setup_page

REPLAY_SEC = 4
LIVE_SEC = 30
MODES = ["과거 공격 재생", "실시간 감시"]
LEVELS = {
    "위험도 5 (최고 위험)": 5,
    "위험도 4 이상 (긴급)": 4,
    "위험도 3 이상 (경계 포함)": 3,
    "위험도 2 이상 (주의 포함)": 2,
    "모든 위험도 (관심 포함)": 1,
}

setup_page("🔔 위협 알림", "위험도 높은 공격을 화면과 텔레그램으로 알립니다")

ss = st.session_state
for key, value in {
    "al_running": False, "al_feed": [], "al_alerted": set(), "al_seen": set(), "al_sent": 0,
    "al_pos": 0, "al_last_tick": 0.0, "al_last_check": None, "al_admin": False,
    "al_chat": alert.default_chat_id(), "al_found": [], "al_token": "",
}.items():
    ss.setdefault(key, value)
ss.setdefault("al_mode", MODES[0])
ss.setdefault("al_level", "위험도 4 이상 (긴급)")

st.markdown("""<style>
.al-banner{border-radius:8px;padding:8px 12px;font-size:13px;font-weight:600;margin-bottom:6px;
  background:rgba(63,94,140,0.09);border:1px solid rgba(63,94,140,0.35);}
.al-banner.replay{background:rgba(224,122,43,0.10);border-color:rgba(224,122,43,0.45);}
.al-wrap{border:1px solid rgba(128,128,128,0.22);border-radius:8px;max-height:460px;overflow-y:auto;}
.al-row{padding:7px 11px;border-bottom:1px solid rgba(128,128,128,0.12);}
.al-row:last-child{border-bottom:none;}
.al-row.urgent{background:rgba(214,69,69,0.11);border-left:3px solid #D64545;}
.al-row.warn{background:rgba(224,122,43,0.09);border-left:3px solid #E07A2B;}
.al-row.caution{background:rgba(217,155,38,0.09);border-left:3px solid #D99B26;}
.al-row.info{background:rgba(43,168,160,0.08);border-left:3px solid #2BA8A0;}
.al-top{display:flex;flex-wrap:wrap;align-items:center;gap:4px 8px;font-size:12px;}
.al-time{font-family:monospace;opacity:0.72;}
.al-badge,.al-ip{font-weight:700;}
.al-row.urgent .al-badge,.al-row.urgent .al-ip{color:#B91C1C;}
.al-row.warn .al-badge,.al-row.warn .al-ip{color:#B45309;}
.al-row.caution .al-badge,.al-row.caution .al-ip{color:#A16207;}
.al-row.info .al-badge,.al-row.info .al-ip{color:#0F766E;}
.al-proto{font-size:10.5px;font-weight:700;opacity:0.7;}
.al-res{margin-left:auto;font-size:11px;font-weight:700;padding:1px 6px;border-radius:4px;
  background:rgba(128,128,128,0.14);}
.al-res.sent{background:rgba(43,168,160,0.18);color:#0F766E;}
.al-res.fail{background:rgba(214,69,69,0.16);color:#B91C1C;}
.al-desc{font-size:12px;opacity:0.85;margin-top:2px;}
</style>""", unsafe_allow_html=True)


def active_token() -> str:
    if ss["al_token"]:
        return ss["al_token"]
    return alert.env_token() if ss["al_admin"] else ""


def telegram_on() -> bool:
    return bool(active_token() and ss["al_chat"])


def tier(sev: int) -> tuple[str, str, str]:
    if sev >= 4:
        return "긴급", "🚨", "urgent"
    if sev == 3:
        return "경계", "🟠", "warn"
    if sev == 2:
        return "주의", "🟡", "caution"
    return "관심", "🟢", "info"


def mask(ip: str) -> str:
    parts = str(ip).split(".")
    return ".".join(parts[:3]) + ".**" if len(parts) == 4 else str(ip)


def kst(ts: pd.Timestamp, fmt: str = "%m-%d %H:%M") -> str:
    return ts.tz_convert("Asia/Seoul").strftime(fmt)


def message(row: pd.Series, replay: bool) -> str:
    sev = int(row["severity"])
    name, icon, _ = tier(sev)
    tag = "[재생] " if replay else ""
    return (
        f"<b>{tag}{icon} {name} 위협 · 위험도 {sev}</b>\n"
        f"IP <code>{html.escape(str(row['src_ip']))}</code> ({html.escape(row['country'])})\n"
        f"{html.escape(row['protocol'].upper())} · {kst(row['ts'])} KST\n"
        f"<b>{html.escape(row['intent'])}</b> · {html.escape(str(row['summary']))}"
    )


def handle(row: pd.Series, replay: bool) -> None:
    sev = int(row["severity"])
    level = LEVELS[ss["al_level"]]
    if sev < level:
        result, cls = "기록만", ""
    elif row["src_ip"] in ss["al_alerted"]:
        result, cls = "같은 IP 생략", ""
    else:
        ss["al_alerted"].add(row["src_ip"])
        name, icon, _ = tier(sev)
        st.toast(f"{name} 위협 · {mask(row['src_ip'])} ({row['country']})", icon=icon)
        if telegram_on():
            err = alert.send(active_token(), message(row, replay), ss["al_chat"])
            if err is None:
                ss["al_sent"] += 1
                result, cls = "텔레그램 전송", "sent"
            else:
                result, cls = f"전송 실패: {err}", "fail"
        else:
            result, cls = "화면 알림", ""
    ss["al_feed"].insert(0, {
        "time": kst(row["ts"]), "sev": sev, "ip": mask(row["src_ip"]), "country": row["country"],
        "proto": row["protocol"].upper(), "desc": str(row["summary"]), "result": result, "cls": cls,
    })
    del ss["al_feed"][60:]


def start() -> None:
    ss.update(al_running=True, al_last_tick=0.0)
    if ss["al_mode"] == MODES[1]:
        ss["al_last_check"] = pd.Timestamp.now(tz="UTC")


def stop() -> None:
    ss["al_running"] = False


def reset() -> None:
    ss.update(al_running=False, al_feed=[], al_alerted=set(), al_seen=set(), al_sent=0, al_pos=0)


def pick_chat(cid: str) -> None:
    ss["al_chat"] = cid


def clear_token() -> None:
    ss.update(al_token="", al_found=[])


# ---- 텔레그램 설정 ----
with st.expander("텔레그램 설정", expanded=not telegram_on()):
    if ss["al_token"]:
        t1, t2 = st.columns([3, 1], vertical_alignment="center")
        t1.caption("직접 넣은 봇 토큰을 쓰는 중입니다. 저장하지 않아서 새로고침하면 지워집니다.")
        t2.button("토큰 지우기", use_container_width=True, on_click=clear_token)
    elif active_token():
        st.caption("Secrets 에 저장된 봇 토큰을 쓰는 중입니다.")
    else:
        if alert.bot_ready() and alert.admin_password():
            st.caption("Secrets 에 저장된 봇이 있습니다. 누구나 이 페이지를 열 수 있어서, "
                       "관리자 암호를 넣은 사람만 그 봇으로 보낼 수 있습니다.")
            with st.form("al_login", border=False):
                pw = st.text_input("관리자 암호", type="password")
                if st.form_submit_button("확인"):
                    if hmac.compare_digest(pw.encode(), alert.admin_password().encode()):
                        ss["al_admin"] = True
                        st.rerun()
                    st.error("암호가 맞지 않습니다.")
            st.caption("다른 봇을 쓰려면 아래에 토큰을 넣으세요.")
        else:
            st.markdown(
                "1. 텔레그램에서 **@BotFather** 에게 `/newbot` 을 보내 봇을 만들고 토큰을 받습니다.\n"
                "2. 알림 받을 채팅방에 봇을 초대하고 그 방에서 `/start` 를 한 번 보냅니다.\n"
                "3. 아래에 봇 토큰을 넣고 **채팅방 찾기**로 받을 방을 고릅니다."
            )
            if alert.bot_ready():
                st.info("Secrets 에 ALERT_PASSWORD 가 없어 저장된 봇은 쓸 수 없습니다. 토큰을 직접 넣으세요.")
        with st.form("al_token_form", border=False):
            tok = st.text_input("봇 토큰", type="password", placeholder="123456789:AAH...")
            if st.form_submit_button("적용"):
                tok = tok.strip()
                if re.fullmatch(r"[0-9]+:[A-Za-z0-9_-]+", tok):
                    ss["al_token"] = tok
                    st.rerun()
                st.error("봇 토큰 형식이 아닙니다. BotFather 가 준 '숫자:영문' 전체를 넣으세요.")
        st.caption("넣은 토큰은 이 접속에서만 쓰고 저장하지 않아서 새로고침하면 지워집니다. 계속 쓰려면 "
                   "Streamlit Cloud 의 Secrets 에 TELEGRAM_BOT_TOKEN·TELEGRAM_CHAT_ID·ALERT_PASSWORD 를 넣으세요.")

    if active_token():
        st.text_input("받을 채팅방 번호", key="al_chat", help="그룹 채팅방은 - 로 시작합니다.")
        if ss["al_chat"] and ss["al_chat"] != alert.default_chat_id():
            st.caption("이 번호는 지금 접속에서만 쓰입니다. 계속 쓰려면 Secrets 의 TELEGRAM_CHAT_ID 에 넣으세요.")
        c1, c2 = st.columns(2)
        if c1.button("채팅방 찾기", use_container_width=True,
                     help="봇을 넣은 채팅방에서 /start 를 보낸 뒤 누르세요."):
            try:
                ss["al_found"] = alert.find_chats(active_token())
                if not ss["al_found"]:
                    st.warning("찾은 채팅방이 없습니다. 봇이 있는 방에서 /start 를 보낸 뒤 다시 누르세요.")
            except RuntimeError as e:
                st.error(f"채팅방을 찾지 못했습니다: {e}")
        if c2.button("테스트 전송", use_container_width=True, disabled=not ss["al_chat"]):
            err = alert.send(
                active_token(),
                f"<b>허니가드 위협 알림 연결 확인</b>\n이 방으로 {html.escape(ss['al_level'])} 공격을 알립니다.",
                ss["al_chat"],
            )
            if err is None:
                st.success("보냈습니다. 텔레그램을 확인하세요.")
            else:
                st.error(f"보내지 못했습니다: {err}")
        for name, cid in ss["al_found"]:
            n1, n2 = st.columns([3, 1], vertical_alignment="center")
            n1.markdown(f"{html.escape(name)} · `{cid}`")
            n2.button("이 방으로", key=f"al_pick_{cid}", on_click=pick_chat, args=(cid,),
                      use_container_width=True)

# ---- 요약 ----
k1, k2 = st.columns(2)
if telegram_on():
    bot = "직접 넣은 봇" if ss["al_token"] else "저장된 봇"
    kpi(k1, "텔레그램 전송", "켜짐", f"{bot} · 채팅방 {html.escape(ss['al_chat'])}")
else:
    reason = ("채팅방 번호 없음" if active_token() else
              "관리자 암호나 봇 토큰 필요" if alert.bot_ready() and alert.admin_password() else "봇 토큰 없음")
    kpi(k1, "텔레그램 전송", "꺼짐", f"{reason} · 화면 알림만")
kpi(k2, "알림 기준", ss["al_level"].split(" (")[0], "같은 IP는 한 번만 알립니다")

# ---- 실행 ----
running = ss["al_running"]
st.radio("알림 기준", list(LEVELS), key="al_level", horizontal=True, disabled=running)
st.radio("방식", MODES, key="al_mode", horizontal=True, disabled=running)
replay = ss["al_mode"] == MODES[0]

if data.sb is None:
    st.error("DB 연결 정보가 없어 위험 세션을 불러올 수 없습니다.")
    st.stop()

try:
    with st.spinner("위험 세션을 불러오는 중입니다..."):
        replay_df = get_threat_mix(6, 6, 3).sort_values("ts").reset_index(drop=True)
except Exception as e:
    st.error(f"위험 세션을 불러오지 못했습니다: {e}")
    st.stop()

last_ts = pd.to_datetime(get_overview().iloc[0]["last_ts"], utc=True)
if replay:
    span = f"{kst(replay_df['ts'].min(), '%m-%d')} ~ {kst(replay_df['ts'].max(), '%m-%d')}" if len(replay_df) else "-"
    st.caption(
        f"센서가 모은 실제 공격 중 위험도별로 고른 {len(replay_df)}건({span})을 시간 순서대로 {REPLAY_SEC}초마다 다시 흘려보냅니다. "
        "알림 기준보다 낮은 건 기록만 남기고, 텔레그램 메시지에는 [재생]이라고 붙습니다."
    )
else:
    st.caption(
        f"{LIVE_SEC}초마다 DB 에 새로 들어온 세션을 확인합니다. AI 가 이미 위험도를 매긴 명령과 같으면 바로 알리고, "
        f"처음 보는 명령은 다음 날 AI 분석이 끝나야 알립니다. 센서는 {kst(last_ts, '%Y-%m-%d %H:%M')} KST 에 "
        "수집을 마쳐서 지금은 새 공격이 들어오지 않습니다."
    )

b1, b2, b3 = st.columns(3)
b1.button("시작", type="primary", use_container_width=True, on_click=start,
          disabled=running or (replay and ss["al_pos"] >= len(replay_df)))
b2.button("정지", use_container_width=True, on_click=stop, disabled=not running)
b3.button("기록 지우기", use_container_width=True, on_click=reset)

interval = REPLAY_SEC if replay else LIVE_SEC


@st.fragment(run_every=interval if running else None)
def feed() -> None:
    # 시간 검사가 없으면 버튼 등으로 페이지 전체가 다시 돌 때마다 재생이 한 칸씩 더 넘어갔다
    if ss["al_running"] and time.time() - ss["al_last_tick"] >= interval - 0.5:
        ss["al_last_tick"] = time.time()
        if replay:
            handle(replay_df.iloc[ss["al_pos"]], replay=True)
            ss["al_pos"] += 1
            if ss["al_pos"] >= len(replay_df):
                ss["al_running"] = False
                st.rerun()
        else:
            since = (ss["al_last_check"] - pd.Timedelta(hours=3)).isoformat()
            ss["al_last_check"] = pd.Timestamp.now(tz="UTC")
            new = get_threats_since(since, LEVELS[ss["al_level"]]).sort_values("ts")
            for _, row in new.iterrows():
                key = (row["sensor_id"], row["session_id"])
                if key not in ss["al_seen"]:
                    ss["al_seen"].add(key)
                    handle(row, replay=False)

    if ss["al_running"] and replay:
        st.markdown(f'<div class="al-banner replay">재생 중 · {ss["al_pos"]} / {len(replay_df)}건 · '
                    f'{REPLAY_SEC}초 간격 · 실제 지난 공격을 다시 보여 주는 중입니다</div>', unsafe_allow_html=True)
    elif ss["al_running"]:
        checked = kst(ss["al_last_check"], "%H:%M:%S")
        st.markdown(f'<div class="al-banner">실시간 감시 중 · 마지막 확인 {checked} · {LIVE_SEC}초 간격</div>',
                    unsafe_allow_html=True)
    elif replay and len(replay_df) and ss["al_pos"] >= len(replay_df):
        st.markdown('<div class="al-banner">재생이 끝났습니다. 다시 보려면 기록 지우기를 누르세요.</div>',
                    unsafe_allow_html=True)

    panel(f"알림 기록 · 텔레그램 {ss['al_sent']}건 보냄")
    if not ss["al_feed"]:
        st.caption("아직 알림이 없습니다. 시작을 누르세요.")
        return
    rows = []
    for e in ss["al_feed"]:
        name, icon, cls = tier(e["sev"])
        rows.append(
            f'<div class="al-row {cls}"><div class="al-top">'
            f'<span class="al-time">{e["time"]}</span><span class="al-badge">{icon} {name}</span>'
            f'<span class="al-ip">{html.escape(e["ip"])} ({html.escape(e["country"])})</span>'
            f'<span class="al-proto">{html.escape(e["proto"])}</span>'
            f'<span class="al-res {e["cls"]}">{html.escape(e["result"])}</span></div>'
            f'<div class="al-desc">{html.escape(e["desc"])}</div></div>'
        )
    st.markdown(f'<div class="al-wrap">{"".join(rows)}</div>', unsafe_allow_html=True)


feed()
