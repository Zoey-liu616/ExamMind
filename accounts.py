import hashlib
import secrets
import os
import re
from pathlib import Path
import streamlit as st

def config(key,default=""):
    if key in os.environ:return os.environ[key]
    try:return st.secrets.get(key,default)
    except FileNotFoundError:return default

import time
import threading

@st.cache_resource(show_spinner=False)
def _session_registry():
    # Shared only in this Streamlit process. Login tickets are indexed by digest. AI settings live only in memory.
    return {}, threading.RLock()


_sessions, _lock = _session_registry()
_lifetime=12*3600

def lookup(token):
    if not isinstance(token,str) or not re.fullmatch(r"[a-f0-9]{64}",token):return None
    digest=hashlib.sha256(token.encode()).digest()
    with _lock:
        record=_sessions.get(digest)
        if not record:return None
        if time.monotonic()>=record["until"] or record["credential"]!=config("LOGIN_"+record["name"].upper()):
            _sessions.pop(digest,None)
            return None
        return record

def identity():
    record=lookup(st.session_state.get("_ticket"))
    if record and record["name"]==st.session_state.get("_account"):return record["name"]
    return ""

def remember_page(area,tab):
    record=lookup(st.session_state.get("_ticket"))
    if record:
        with _lock:
            record["page"]=(area,tab,st.session_state.get("_subject","base"))

def browser_session(mode, token=""):
    """One acknowledged operation per tab. Browser data alone never identifies a user."""
    state = st.session_state
    op = state.setdefault("_tab_op_" + mode, secrets.token_hex(12))
    bridge = st.components.v2.component("exammind_tab_auth_v2", html="<span hidden></span>", js="""
export default function render({data, setStateValue, parentElement}) {
    const marker = parentElement.querySelector("span") || parentElement;
    if (marker.__examMindOp === data.op) return;
    marker.__examMindOp = data.op;
    const path = location.pathname.replace(/[/]+$/, "") || "/";
    const key = "exammind.session.v1." + path;
    const reply = {op: data.op, status: "ok"};
    try {
        if (data.mode === "read") {
            reply.token = sessionStorage.getItem(key) || "";
        } else if (data.mode === "write") {
            sessionStorage.setItem(key, data.token);
            if (sessionStorage.getItem(key) !== data.token) reply.status = "blocked";
        } else if (data.mode === "clear") {
            sessionStorage.removeItem(key);
        }
    } catch (_) {
        reply.status = "blocked";
    }
    setStateValue("reply", reply);
}
""")
    result = bridge(data={"mode":mode,"op":op,"token":token}, key="tab_auth_"+op,
                    on_reply_change=lambda: None)
    reply = getattr(result, "reply", None)
    if isinstance(reply, dict) and reply.get("op")==op:
        return reply
    return None


def _restore_tab():
    state = st.session_state
    if identity():
        return
    if "_ticket" in state:
        logout()
    if state.get("_clear_tab"):
        if browser_session("clear") is None:
            st.stop()
        state.pop("_clear_tab",None)
    if state.get("_checked_tab"):
        return
    reply = browser_session("read")
    if reply is None:
        st.stop()
    state["_checked_tab"] = True
    if reply.get("status") != "ok":
        state["_tab_notice"] = "浏览器禁止了标签页存储。仍可登录，但刷新后需要重新登录。"
        return
    token = reply.get("token")
    if not token:
        return
    record = lookup(token)
    if not record:
        state["_tab_notice"] = "登录已过期，或服务已重启，请重新登录。"
        return
    state.update(_account=record["name"], _ticket=token, _tab_saved=True)
    if record.get("page"):
        area, tab, sid = record["page"]
        state.update(area=area, _subject=sid)
        state["section_"+area] = tab
    st.rerun()


def account_dir():
    name=identity()
    if not name:st.stop()
    folder=Path(__file__).resolve().parent/"private_data"/name
    folder.mkdir(parents=True,exist_ok=True)
    return folder

def data_dir():
    root=account_dir()
    sid=st.session_state.get("_subject","base")
    if sid=="base":return root
    if not re.fullmatch("[0-9a-f]{32}",sid):st.stop()
    folder=root/"subjects"/sid
    folder.mkdir(parents=True,exist_ok=True)
    return folder

def signin():
    name=st.session_state["login_name"].strip().lower()
    supplied=hashlib.sha256(st.session_state["login_pass"].encode()).hexdigest()
    if re.fullmatch("[a-z][a-z0-9_]{0,30}",name) and secrets.compare_digest(config("LOGIN_"+name.upper()),supplied):
        token=secrets.token_hex(32)
        now=time.monotonic()
        with _lock:
            for k in [k for k,v in _sessions.items() if v["until"]<=now]:del _sessions[k]
            _sessions[hashlib.sha256(token.encode()).digest()]=dict(name=name,credential=supplied,until=now+_lifetime)
        st.session_state.clear()
        st.session_state.update(_account=name,_ticket=token)
    else:
        st.session_state["_bad_login"]=True

def logout():
    token=st.session_state.get("_ticket","")
    with _lock:
        _sessions.pop(hashlib.sha256(token.encode()).digest(),None)
    st.session_state.clear()
    st.session_state.update(_checked_tab=True, _clear_tab=True)

def require_user():
    from look import theme,brand,hero
    theme()
    _restore_tab()
    state = st.session_state
    if identity() and not state.get("_tab_saved"):
        reply = browser_session("write", state["_ticket"])
        if reply is None:
            st.caption("正在保存当前标签页的登录状态…")
            st.stop()
        state["_tab_saved"] = True
        if reply.get("status") != "ok":
            state["_tab_notice"] = "浏览器未能保存登录状态。当前仍可使用，刷新后可能需要重新登录。"
    if state.get("_tab_notice"):
        st.warning(state["_tab_notice"])
    if not identity():
        brand()
        with st.container(key="welcome"):
            left,right=st.columns([1.48,1],gap="large",vertical_alignment="center")
        with left:
            hero()
        with right:
            st.markdown('<div class="emhello">欢迎回来</div>',unsafe_allow_html=True)
            if not config("LOGIN_TEACHER"):
                st.info("尚未设置账号。请在本机运行 python start.py，或在云端配置 Secrets。")
                st.stop()
            with st.form("signin",clear_on_submit=True):
                st.text_input("账号",key="login_name")
                st.text_input("口令",type="password",key="login_pass")
                st.form_submit_button("登录",type="primary",width="stretch",on_click=signin)
            if st.session_state.get("_bad_login"):st.error("账号或口令不正确")
            st.stop()
    data_dir()

def _settings():
    record=lookup(st.session_state.get("_ticket"))
    if record and record["name"]==st.session_state.get("_account"):
        return record
    return None


def _expire_ai(digest, deadline):
    with _lock:
        record=_sessions.get(digest)
        if record and record["until"]==deadline:
            record.pop("ai_value",None)


def save_ai_setting(field,value):
    if field not in ("ai_value","ai_model"):
        raise ValueError("未知设置")
    with _lock:
        record=_settings()
        if record is None:
            st.stop()
        if value:
            if field=="ai_value" and not record.get("scheduled"):
                digest=hashlib.sha256(st.session_state["_ticket"].encode()).digest()
                timer=threading.Timer(max(0,record["until"]-time.monotonic()),_expire_ai,args=(digest,record["until"]))
                timer.daemon=True
                timer.start()
                record["scheduled"]=True
            record[field]=value
        else:
            record.pop(field,None)


def temporary_ai_key():
    with _lock:
        record=_settings()
        return record.get("ai_value","") if record else ""


def ai_key():
    name=identity()
    if not name:return ""
    return temporary_ai_key() or config("DEEPSEEK_API_KEY_"+name.upper())


def model_name():
    with _lock:
        record=_settings()
        if record and record.get("ai_model"):
            return record["ai_model"]
    return config("EXAMMIND_MODEL","deepseek-flash")
