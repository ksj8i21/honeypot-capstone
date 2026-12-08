"""텔레그램 봇으로 위협 알림 보내기.

Streamlit Cloud 의 Secrets(또는 로컬 .env)에서 읽는 값
- TELEGRAM_BOT_TOKEN : BotFather 가 준 봇 토큰
- TELEGRAM_CHAT_ID   : 알림을 받을 채팅방 번호 (그룹은 - 로 시작)
- ALERT_PASSWORD     : 대시보드에서 전송을 켜는 관리자 암호
"""
import json
import os
import urllib.error
import urllib.request

API = "https://api.telegram.org/bot{token}/{method}"


def _token() -> str:
    return os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()


def bot_ready() -> bool:
    return bool(_token())


def default_chat_id() -> str:
    return os.environ.get("TELEGRAM_CHAT_ID", "").strip()


def admin_password() -> str:
    return os.environ.get("ALERT_PASSWORD", "")


def _call(method: str, payload: dict | None = None) -> dict:
    req = urllib.request.Request(
        API.format(token=_token(), method=method),
        data=json.dumps(payload or {}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as res:
            return json.load(res)
    except urllib.error.HTTPError as e:
        try:
            return json.load(e)
        except ValueError:
            return {"ok": False, "description": f"HTTP {e.code}"}
    except OSError as e:
        return {"ok": False, "description": str(getattr(e, "reason", e))}


def send(text: str, chat_id: str) -> str | None:
    """보내면 None, 못 보내면 텔레그램이 알려 준 이유"""
    res = _call("sendMessage", {
        "chat_id": chat_id, "text": text,
        "parse_mode": "HTML", "disable_web_page_preview": True,
    })
    return None if res.get("ok") else res.get("description", "알 수 없는 오류")


def find_chats() -> list[tuple[str, str]]:
    """봇이 최근에 받은 메시지에서 (채팅방 이름, 번호) 목록"""
    res = _call("getUpdates")
    if not res.get("ok"):
        raise RuntimeError(res.get("description", "알 수 없는 오류"))
    chats = {}
    for upd in res.get("result", []):
        for key in ("message", "my_chat_member", "edited_message", "channel_post"):
            chat = (upd.get(key) or {}).get("chat")
            if chat:
                person = " ".join(filter(None, [chat.get("first_name"), chat.get("last_name")]))
                chats[str(chat["id"])] = chat.get("title") or person or chat.get("username") or "이름 없음"
    return [(name, cid) for cid, name in chats.items()]
