from accounts import data_dir
import hashlib
import json
import re
import os
import uuid
from pathlib import Path
from collections import Counter


def records(data):
    if isinstance(data,dict):
        if any(k in data for k in ("question","stem","question_text")):
            return [data]
        for key in ("wrong_questions","items","questions"):
            if isinstance(data.get(key),list):
                return records(data[key])
        data=list(data.values())
    if not isinstance(data,list) or not all(isinstance(r,dict) for r in data):
        return []
    result=[]
    for r in data:
        row=dict(r)
        for name in ("item","question_data","original_question","question"):
            if isinstance(r.get(name),dict):
                row.update(r[name])
        result.append(row)
    return result


def source(row):
    value=row.get("source") or row.get("file_name") or row.get("course") or "未记录来源"
    return str(value).replace(chr(92),"/").split("/")[-1].strip() or "未记录来源"


def number(r):
    try:return int(r.get("page") or r.get("first") or r.get("page_number"))
    except (TypeError,ValueError):return 0


def parse(text):
    rows=[]
    for line in text.splitlines():
        if not line.strip():continue
        m=re.fullmatch(r"\s*(\d+)\s*[-–—至]\s*(\d+)\s+(.+)",line)
        if not m or not m[3].strip():raise ValueError("每行请写起止页和章节名称，例如 1-12 布尔代数")
        a,b=int(m[1]),int(m[2])
        if a<1 or b<a or any(a<=y and b>=x for x,y,_ in rows):
            raise ValueError("页码从 1 开始，结束页不能小于起始页，各章不能重叠。")
        rows.append((a,b,m[3].strip()))
    return rows


def config(src):
    return (data_dir() / "wrong_chapters")/(hashlib.sha256(src.encode()).hexdigest()+".txt")


def rules(src):
    f=config(src)
    try:manual=parse(f.read_text(encoding="utf-8")) if f.exists() else []
    except (OSError,ValueError):manual=[]
    toc=[]
    pdf=(data_dir() / "uploads")/src
    if pdf.is_file() and pdf.suffix.lower()==".pdf":
        try:
            import pymupdf
            with pymupdf.open(pdf) as doc:
                toc=sorted((p,t.strip()) for level,t,p in doc.get_toc() if level==1 and 0<p<=len(doc) and t.strip())
        except Exception:pass
    return manual,toc


def chapter(row,rule):
    page=number(row)
    manual,toc=rule
    for a,b,title in manual:
        if a<=page<=b:return title
    if row.get("chapter"):return str(row["chapter"])
    for a,t in reversed(toc):
        if a<=page:return t
    return "未分章"


def pick(st,rows,slot,fixed=None):
    counts=Counter(source(r) for r in rows)
    if fixed is None:
        fixed=st.selectbox("按课件筛选",[None]+sorted(counts),format_func=lambda s:f"{s}（{counts[s]} 题）" if s else f"全部课件（{len(rows)} 题）",key=slot+"_source")
    if fixed and fixed!="未记录来源":
        f=config(fixed)
        with st.expander("自定义章节 · 按 PDF 页码"):
            st.caption("每行一章，使用 PDF 实际页码。自定义范围优先，留空保存可恢复自动分类。")
            try:
                raw=f.read_text(encoding="utf-8") if f.exists() else ""
                with st.form(slot+f.stem):
                    value=st.text_area("页码范围和章节名称",value=raw,placeholder="1-12 布尔代数\n13-35 卡诺图",key=slot+"text"+f.stem)
                    if st.form_submit_button("保存章节"):
                        parse(value)
                        f.parent.mkdir(parents=True,exist_ok=True)
                        tmp=f.with_suffix("."+uuid.uuid4().hex+".tmp")
                        tmp.write_text(value,encoding="utf-8")
                        os.replace(tmp,f)
                        st.success("已保存，当前课件的旧错题也会应用。")
            except (OSError,ValueError) as e:st.error(str(e))
    chosen=[r for r in rows if fixed is None or source(r)==fixed]
    lookup={s:rules(s) for s in set(source(r) for r in chosen)}
    pairs=[(r,chapter(r,lookup[source(r)])) for r in chosen]
    sizes=Counter(c for r,c in pairs)
    section=st.selectbox("按章节筛选",[None]+sorted(sizes),format_func=lambda x:f"{x}（{sizes[x]} 题）" if x else "全部章节",key=slot+"chapter"+str(fixed)+hashlib.sha256(str(sorted(sizes)).encode()).hexdigest()[:10])
    if "未分章" in sizes:
        st.caption("缺少章节或页码的题保留在「未分章」。选定一份课件后可自定义章节。")
    return [(r,c) for r,c in pairs if section is None or c==section]


def browse(st,load,manage,fmt):
    mode=st.radio("查看方式",["分类浏览","重做与管理"],horizontal=True,key="wb_mode_v1")
    if mode=="重做与管理":
        manage()
        return
    rows=records(load())
    if not rows or not all(isinstance(r.get("question") or r.get("stem") or r.get("question_text"),str) for r in rows):
        st.info("暂无可分类的记录。可切换到「重做与管理」查看原列表。")
        return
    kinds={"Multiple Choice":"选择题","Fill in the Blank":"填空题","Short Answer":"简答题","Calculation":"计算题"}
    kind=st.selectbox("题型",[None]+[k for k in kinds if any(q.get("type")==k for q in rows)],format_func=lambda k:kinds.get(k,"全部题型"))
    pairs=pick(st,[q for q in rows if not kind or q.get("type")==kind],"wb_mock")
    st.caption(f"共 {len(pairs)} 题 · 标记掌握或删除请切换到「重做与管理」")
    for i,(r,c) in enumerate(pairs,1):
        with st.container(border=True):
            st.caption(kinds.get(r.get("type"),"其他")+" · "+r.get("reason","回答错误")+" · "+f"{source(r)} · {c} · "+(f"第 {number(r)} 页" if number(r) else "未记录页码"))
            st.markdown(str(i)+". "+fmt(r.get("question") or r.get("stem") or r.get("question_text")))
            options=r.get("options") or []
            if isinstance(options,dict):options=[str(k)+". "+str(v) for k,v in options.items()]
            if isinstance(options,list):
                for j,opt in enumerate(options):
                    text=str(opt)
                    st.markdown(fmt(text if re.match(r"^[A-Z][.、)]",text) else chr(65+j)+". "+text))
            with st.expander("查看答案及解析"):
                for label,field in [("我的答案","user_answer"),("参考答案","answer"),("解析","explanation")]:
                    value=r.get(field) or (r.get("correct_answer") if field=="answer" else None)
                    if value is not None:st.markdown(label+"　"+fmt(str(value)))


def examples(st,pdf,visible):
    rows=[dict(r,source=pdf.name) for r in visible]
    return [r for r,c in pick(st,rows,"wb_examples",pdf.name)]
