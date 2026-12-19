import json
import sqlite3
from contextlib import contextmanager,closing
from uuid import uuid4
from pathlib import Path
import streamlit as st
from accounts_bc import data_dir

@contextmanager
def store():
    with closing(sqlite3.connect(data_dir()/"exam_draft.sqlite3",timeout=8)) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS draft (slot INTEGER PRIMARY KEY, uid TEXT, paper TEXT, answers TEXT, result TEXT)")
        yield db

def begin(course,local,exam,knowledge):
    parts=course if isinstance(course,tuple) else (course,)
    refs={(q["source"],str(q["page"])) for q in exam}
    paper=dict(parts=[p.name for p in parts],local=local,exam=exam,
               notes=[r for r in knowledge if (r["source"],str(r["page"])) in refs])
    with store() as db:
        db.execute("INSERT OR REPLACE INTO draft VALUES(1,?,?,?,NULL)",(uuid4().hex,json.dumps(paper,ensure_ascii=False),"{}"))
    st.session_state["_setup_exam"]=False
    st.session_state.pop("paper_id",None)

def save(uid,key):
    try:
        with store() as db:
            db.execute("BEGIN IMMEDIATE")
            row=db.execute("SELECT answers FROM draft WHERE uid=? AND result IS NULL",(uid,)).fetchone()
            if not row:return
            answers=json.loads(row[0])
            answers[key]=st.session_state.get(key)
            db.execute("UPDATE draft SET answers=? WHERE uid=?",(json.dumps(answers),uid))
    except sqlite3.Error:
        st.session_state["_save_failure"]=True

def finish(uid,exam,result):
    payload=dict(result,weak_topics=list(result["weak_topics"].items()))
    answers={k:st.session_state.get(k) for k in (f"answer_{q['id']}" for q in exam)}
    with store() as db:
        return db.execute("UPDATE draft SET answers=?,result=? WHERE uid=? AND result IS NULL",
                          (json.dumps(answers),json.dumps(payload),uid)).rowcount==1

def mode(setup):
    st.session_state.pop("paper_id",None)
    st.session_state["_setup_exam"]=setup

def current():
    with store() as db:
        row=db.execute("SELECT uid,paper,answers,result FROM draft WHERE slot=1").fetchone()
    if not row:return None
    uid,raw,saved,result=row
    s=st.session_state
    if s.get("_setup_exam"):
        st.button("返回上次试卷" if result else "继续上次答题",on_click=mode,args=(False,))
        if not result:st.caption("每科保留最近一套自选试卷。新卷生成成功后会替换上次进度。")
        return None
    paper=json.loads(raw)
    answers=json.loads(saved)
    fresh=s.get("paper_id")!=uid or s.get("submitted")!=bool(result)
    if fresh:
        for key in list(s):
            if key.startswith("answer_"):del s[key]
        s.pop("exam_result",None)
        s.pop("_save_failure",None)
        s["practice_sets"]={}
    s.update(paper_id=uid,exam=paper["exam"],submitted=bool(result))
    for key,value in answers.items():
        if value is not None and s.get(key)!=value and not s.get("_save_failure"):s[key]=value
    if result:
        stats=json.loads(result)
        stats["weak_topics"]={tuple(k):v for k,v in stats["weak_topics"]}
        s["exam_result"]=stats
    if s.get("_save_failure"):st.error("答案保存失败，请勿刷新。请检查磁盘空间与文件权限。")
    parts=tuple(data_dir()/"processed"/n for n in paper["parts"] if n not in ("",".","..") and Path(n).name==n)
    return (parts if len(parts)>1 else parts[0]),paper["notes"]
