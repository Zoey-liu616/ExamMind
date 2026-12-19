import sqlite3
from contextlib import closing
from uuid import uuid4
import unicodedata
import streamlit as st
from accounts import account_dir

def database():
    return sqlite3.connect(account_dir() / "subjects.sqlite3", timeout=8)

def initialize():
    with closing(database()) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS subjects (id TEXT PRIMARY KEY, name TEXT, normalized TEXT UNIQUE)")
        db.execute("CREATE TABLE IF NOT EXISTS preference (slot INTEGER PRIMARY KEY, id TEXT)")
        db.execute("INSERT OR IGNORE INTO subjects VALUES ('base','未分类','未分类')")
        names=dict(db.execute("SELECT id,name FROM subjects ORDER BY rowid"))
        saved=db.execute("SELECT id FROM preference WHERE slot=1").fetchone()
    current=st.session_state.get("_subject",saved[0] if saved else "base")
    st.session_state["_subject"]=current if current in names else "base"
    st.session_state["_catalog"]=names

def switch(sid):
    with closing(database()) as db, db:
        if not db.execute("SELECT 1 FROM subjects WHERE id=?",(sid,)).fetchone():
            return
        db.execute("INSERT OR REPLACE INTO preference VALUES (1,?)",(sid,))
    for k in list(st.session_state):
        if not k.startswith("section_") and k not in {"_account","_ticket","_session_token","_session_model","area","_subject","_catalog"}:
            del st.session_state[k]
    st.session_state["_subject"]=sid

def choose(value):
    st.session_state.pop("_subject_warning",None)
    name=" ".join(value.split())
    if not name:
        # Clearing the picker cancels the change. Keep the current subject.
        st.session_state["_subject_rev"]=st.session_state.get("_subject_rev",0)+1
        return
    if len(name)>32 or not all(c.isprintable() for c in name):
        st.session_state["_subject_warning"]="科目名最多 32 个字符，请勿使用不可见字符。"
        st.session_state["_subject_rev"]=st.session_state.get("_subject_rev",0)+1
        return
    normalized=unicodedata.normalize("NFKC",name).casefold()
    with closing(database()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        found=db.execute("SELECT id FROM subjects WHERE normalized=?",(normalized,)).fetchone()
        if found:
            sid=found[0]
        elif db.execute("SELECT id,name FROM subjects").fetchall()==[("base","未分类")]:
            sid="base"
            db.execute("UPDATE subjects SET name=?,normalized=? WHERE id='base'",(name,normalized))
        else:
            sid=uuid4().hex
            db.execute("INSERT INTO subjects VALUES (?,?,?)",(sid,name,normalized))
    if sid!=st.session_state["_subject"]:
        switch(sid)
    st.session_state["_subject_rev"]=st.session_state.get("_subject_rev",0)+1

_HTML = """
<div class="subject">
  <label for="pick">当前科目</label>
  <div class="field">
    <input id="pick" role="combobox" aria-expanded="false" aria-controls="options"
           aria-autocomplete="list" autocomplete="off" placeholder="选择或输入新科目">
    <span aria-hidden="true">⌄</span>
  </div>
  <div id="options" role="listbox" hidden></div>
</div>
"""
_CSS = """
.subject{font:inherit;color:#132e58;width:100%}
label{display:block;margin:0 0 6px;font-size:14px}
.field{position:relative}
input{font:inherit;box-sizing:border-box;width:100%;border:1px solid #c3cee1;
 background:white;border-radius:9px;padding:10px 34px 10px 12px;color:inherit}
input:focus{outline:2px solid #1676c8;outline-offset:-1px}
.field span{pointer-events:none;position:absolute;right:14px;top:50%;transform:translateY(-60%);font-size:21px}
#options{margin-top:4px;border-radius:9px;padding:4px;background:white;border:1px solid #d7e1ef;max-height:190px;overflow:auto}
[role=option]{cursor:pointer;padding:8px;border-radius:6px;overflow-wrap:anywhere}
[role=option]:hover,[aria-selected=true]{background:#eaf3ff;color:#085ba4}
"""
_JS = r"""
export default function render({parentElement,data,setTriggerValue}) {
    const input=parentElement.querySelector('#pick');
    const list=parentElement.querySelector('#options');
    const norm=s=>s.trim().replace(/\s+/g,' ').normalize('NFKC').toLowerCase();
    const current=data.current;
    let rows=[],index=0,composing=false;
    function close(){
        list.hidden=true;
        input.value=current;
        input.setAttribute('aria-expanded','false');
        input.removeAttribute('aria-activedescendant');
    }
    function commit(name){
        close();
        input.blur();
        if(name && name!==current)setTriggerValue('choice',name);
    }
    function highlight(){
        Array.from(list.children).forEach((el,i)=>el.setAttribute('aria-selected',String(i===index)));
        const active=list.children[index];
        if(active){
            input.setAttribute('aria-activedescendant',active.id);
            if(active.offsetTop<list.scrollTop || active.offsetTop+active.offsetHeight>list.scrollTop+list.clientHeight)
                active.scrollIntoView({block:'nearest'});
        }
    }
    function show(value){
        const entered=value.trim().replace(/\s+/g,' ');
        const q=norm(entered);
        const exact=data.names.find(n=>norm(n)===q);
        rows=data.names.filter(n=>norm(n).includes(q));
        const create=!!q && !exact;
        if(create)rows.unshift(entered);
        index=exact?rows.indexOf(exact):q?0:Math.max(0,rows.indexOf(current));
        list.replaceChildren();
        rows.forEach((name,i)=>{
            const el=document.createElement('div');
            el.id='subject-option-'+i;
            el.setAttribute('role','option');
            el.textContent=create && i===0?'＋ 新建「'+name+'」':name;
            el.onmousedown=e=>e.preventDefault();
            el.onclick=()=>commit(name);
            list.appendChild(el);
        });
        list.hidden=false;
        input.setAttribute('aria-expanded','true');
        highlight();
    }
    close();
    input.onfocus=()=>{input.select();show('')};
    input.onclick=()=>{if(list.hidden)show('');if(input.value===current)input.select()};
    input.onblur=close;
    input.oncompositionstart=()=>{composing=true};
    input.oncompositionend=()=>{composing=false;show(input.value)};
    input.oninput=()=>{if(!composing)show(input.value)};
    input.onkeydown=e=>{
        if(composing || e.isComposing || e.keyCode===229)return;
        if(e.key==='Escape'){e.preventDefault();input.blur();return}
        if(e.key==='ArrowDown'||e.key==='ArrowUp'){
            e.preventDefault();
            if(list.hidden)show('');
            index=(index+(e.key==='ArrowDown'?1:-1)+rows.length)%rows.length;
            highlight();
        }else if(e.key==='Enter'){
            e.preventDefault();
            commit(rows[index]);
        }
    };
}
"""


def selector(editable=False):
    state=st.session_state
    names=state["_catalog"]
    sid=state["_subject"]
    key=f"subject_picker_{editable}_{sid}_{state.get('_subject_rev',0)}"
    picker=st.components.v2.component("exammind_subject_v3",html=_HTML,css=_CSS,js=_JS)
    event=picker(data={"current":names[sid],"names":list(names.values())},
                 key=key,on_choice_change=lambda:None)
    value=getattr(event,"choice",None)
    if isinstance(value,str) and value.strip():
        choose(value)
        st.rerun()
    warning=state.pop("_subject_warning",None)
    if warning:st.warning(warning)
    return names[sid]


def controls():
    return selector(True)
