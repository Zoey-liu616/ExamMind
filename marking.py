import json
import streamlit as st
from accounts_bc import ai_key
import exam_draft
from grading import grade,summarize,suggest,YES,NO,WAIT,EMPTY
from wrong_questions import load_wrong_questions,save_wrong_questions

def match(q):
    return tuple(str(q.get(k,"")) for k in ("question","source","page","type"))

def collect(pairs,reason):
    rows=load_wrong_questions()
    index={match(r):r for r in rows}
    from uuid import uuid4
    for q,a in pairs:
        key=match(q)
        old=index.get(key)
        if old is None:
            old=dict(q,wrong_id=uuid4().hex,wrong_count=0,status="未掌握")
            rows.append(old)
            index[key]=old
        elif reason!=NO:continue
        event=st.session_state["paper_id"]+"_"+str(q["id"])
        if reason==NO:
            if event==old.get("_event"):continue
            old.update(q)
            old["_event"]=event
            old["wrong_count"]+=1
        old.update(user_answer=a or "",status="未掌握",reason=reason)
    save_wrong_questions(rows)

def answer(q):
    return st.session_state.get(f"answer_{q['id']}") or ""

def submit(exam):
    rows=[dict(id=q["id"],status=grade(q,answer(q))) for q in exam]
    if exam_draft.finish(st.session_state["paper_id"],exam,summarize(exam,rows)):
        errors=[(q,answer(q)) for q,r in zip(exam,rows) if r["status"]==NO]
        if errors:collect(errors,NO)
    st.rerun()

def revise(exam,updates):
    uid=st.session_state["paper_id"]
    pending=[]
    with exam_draft.store() as db:
        db.execute("BEGIN IMMEDIATE")
        row=db.execute("SELECT result FROM draft WHERE uid=?",(uid,)).fetchone()
        if not row or not row[0]:return
        rows=json.loads(row[0])["results"]
        for q,r in zip(exam,rows):
            patch=updates.get(q["id"])
            if not patch:continue
            if patch.get("status")==NO and r["status"]!=NO:pending.append((q,answer(q)))
            r.update(patch)
        result=summarize(exam,rows)
        result["weak_topics"]=list(result["weak_topics"].items())
        db.execute("UPDATE draft SET result=? WHERE uid=?",(json.dumps(result),uid))
    if pending:collect(pending,NO)

def review(exam):
    result=st.session_state["exam_result"]
    if result.get("version")!=2:
        revise(exam,{q["id"]:dict(status=grade(q,answer(q))) for q in exam if not q.get("options") or not answer(q)})
        st.rerun()
    return {match(x) for x in load_wrong_questions()}

def tools(q,exam,existing,generate,fmt):
    s=st.session_state
    row=next(r for r in s["exam_result"]["results"] if r["id"]==q["id"])
    status=row["status"]
    uid=s["paper_id"]+"_"+str(q["id"])
    st.caption(status+(" · 已在错题本" if match(q) in existing else ""))
    if match(q) not in existing and st.button("加入错题本",key="keep_"+uid,type="tertiary"):
        collect([(q,answer(q))],EMPTY if status==EMPTY else "主动收藏")
        st.rerun()
    if status!=WAIT and not row.get("ai"):return
    if row.get("ai"):
        ai=row["ai"]
        st.markdown("**AI 建议 · "+{"correct":"正确","wrong":"错误","review":"需核对"}[ai["verdict"]]+"**")
        st.markdown(fmt(ai["zh"]))
        st.markdown(fmt(ai["en"]))
    elif ai_key():
        if st.button("AI 批改",key="judge_"+uid,help="发送本题、参考解析和你的答案，消耗 API 额度。确认后才计分。"):
            try:
                with st.spinner("正在核对解题步骤…"):
                    feedback=suggest(q,answer(q),generate)
                revise(exam,{q["id"]:dict(ai=feedback)})
                st.rerun()
            except ValueError as e:st.warning(str(e))
    else:st.caption("可自行核对。启用 AI 后可获取双语批改建议。")
    if status==WAIT:
        a,b=st.columns(2)
        for col,label,value in [(a,"我答对了",YES),(b,"我答错了",NO)]:
            if col.button(label,key=label+uid):
                revise(exam,{q["id"]:dict(status=value)})
                st.rerun()

def summary(exam):
    result=st.session_state["exam_result"]
    rows=result["results"]
    n=result["graded_count"]
    a,b,c=st.columns(3)
    a.metric("答对 / 已判",f"{result['correct_count']} / {n}")
    b.metric("待核对",sum(r["status"]==WAIT for r in rows))
    empty=[q for q,r in zip(exam,rows) if r["status"]==EMPTY]
    c.metric("未作答",len(empty))
    existing={match(x) for x in load_wrong_questions()}
    todo=[(q,"") for q in empty if match(q) not in existing]
    if todo and st.button(f"把剩余 {len(todo)} 道未答题加入错题本"):
        collect(todo,EMPTY)
        st.rerun()
