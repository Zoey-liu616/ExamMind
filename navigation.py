from accounts import identity,ai_key,logout,data_dir
import streamlit as st
import json
import exam_sop_local as sop

menus={
    "组卷考试":["自选题型","历年原卷重做","按历年卷出题"],
    "做练习":["课件例题"],
    "复习课件":["阅读原页","导图与笔记","知识点速记","课件问答"],
    "错题本":["模拟考试","课件错题","历年卷错题"],
    "资料管理":["课件管理"]
}

def go(area,tab):
    st.session_state.area=area
    st.session_state["section_"+area]=tab

def link(label,area,tab,key):
    st.button(label,key=key,on_click=go,args=(area,tab))

def panel():
    from welcome_guide import show_guide
    show_guide()
    area,tab=render_panel()
    from accounts import remember_page
    remember_page(area,tab)
    return area,tab

def render_panel():
    st.markdown("""<style>
    .stMainBlockContainer{max-width:1080px;padding-top:3.7rem}
    [data-testid="stSidebar"] .stButton button{justify-content:flex-start;border-radius:10px}
    [data-testid="stSidebar"] h2{letter-spacing:-.7px}
    [data-testid="stMain"] h1{font-size:1.95rem;letter-spacing:-.5px}
    [data-testid="stMain"] h2{font-size:1.55rem}
    [data-testid="stMain"] h3{font-size:1.13rem}
    </style>""",unsafe_allow_html=True)
    area=st.session_state.setdefault("area","组卷考试")
    with st.sidebar:
        from look import brand
        brand()
        if area!="资料管理":
            from subject_ui import selector
            selector()
        for title,parts in menus.items():
            st.button(title,width="stretch",type="primary" if title==area else "tertiary",on_click=go,args=(title,parts[0]),key="nav_"+title)
        st.divider()
        st.caption(identity()+"　·　"+("AI 已配置" if ai_key() else "本地模式"))
        with st.expander("AI 设置"):
            from accounts import model_name,save_ai_setting,temporary_ai_key
            choices={"deepseek-flash":"DeepSeek Flash","deepseek-v4-pro":"DeepSeek V4 Pro"}
            current=model_name()
            if current not in choices:current="deepseek-flash"
            if "_model_picker" not in st.session_state:
                st.session_state["_model_picker"]=current
            model=st.selectbox("模型",list(choices),format_func=choices.get,key="_model_picker")
            save_ai_setting("ai_model",model)
            if model=="deepseek-v4-pro":st.caption("Pro 费用较高，后续 AI 请求将使用此模型。")
            if not ai_key():
                st.caption("选做。开启后可提取知识点、按课件出题和问答。请求会发送相关内容并消耗额度。只在自己的电脑或可信站点使用。")
                st.caption("密钥保存在本次登录的服务器内存中，最长 12 小时。")
                with st.form("connect",clear_on_submit=True):
                    token=st.text_input("DeepSeek API Key",type="password")
                    if st.form_submit_button("本次登录启用") and token.strip():
                        save_ai_setting("ai_value",token.strip())
                        st.rerun()
            elif temporary_ai_key():
                st.caption("刷新可继续使用，退出登录后清除。")
                if st.button("清除本次密钥"):
                    save_ai_setting("ai_value","")
                    st.rerun()
            else:st.caption("此账号已由管理员配置。")
            if ai_key() and st.button("测试 AI 连接",help="只向 DeepSeek 发送一句测试语，不发送课件。会消耗少量额度。"):
                from llm_test import generate_answer
                try:
                    with st.spinner("正在检查模型响应…"):
                        generate_answer("Reply only with OK.")
                    st.success(choices[model]+" 已连接。")
                except ValueError as exc:
                    st.error(str(exc))
        from welcome_guide import help_menu
        help_menu()
        st.button("退出登录",type="tertiary",on_click=logout)
    if len(menus[area])==1:return area,menus[area][0]
    st.title(area)
    tab=st.radio("选择任务",menus[area],key="section_"+area,horizontal=True,label_visibility="collapsed")
    return area,tab

def pick_scope(names):
    st.session_state["exam_files"]=list(names)
    st.session_state["_saved_scope"]=list(names)

def remember_scope():
    st.session_state["_saved_scope"]=list(st.session_state["exam_files"])

def prepare_missing(files):
    from document_processor import extract_pdf,create_chunks,save_chunks
    from knowledge import generate_knowledge
    bar=st.progress(0,text="正在读取 PDF")
    for i,p in enumerate(files):
        try:
            proc=data_dir()/"processed"/p.stem
            if not (proc/"chunks.json").is_file():
                chunks=create_chunks(extract_pdf(p))
                if not chunks:raise ValueError("没有可读取的文字，请使用文字版 PDF。")
                save_chunks(p,chunks)
            def progress(done,total):
                bar.progress((i+done/max(total,1))/len(files),text=f"{p.name} · {done}/{total}")
            if not generate_knowledge(p,batch_size=5,progress_callback=progress):
                raise ValueError("未提取到可用知识点。")
        except Exception as exc:
            bar.empty()
            st.error(f"{p.name} 未完成提取，已保留已完成的进度。{exc}")
            return
    st.rerun()

class _ExamControls:
    """仅在组卷时沿用混合模式，保留原模块的历年卷选择流程。"""
    def __init__(self, ui):
        self.ui = ui

    def radio(self, label, options, **kwargs):
        if label == "卡诺图变量数" and "三、四变量混合" in options:
            return "三、四变量混合"
        return self.ui.radio(label, options, **kwargs)

    def __getattr__(self, name):
        return getattr(self.ui, name)


def setup():
    root=data_dir()
    pdfs={p.name:p for p in sorted((root/"uploads").glob("*.pdf")) if p.is_file()}
    names=list(pdfs)
    knowledge=[]
    items=None
    difficulty="medium"
    focus=[]
    verify=False
    local=False
    if names:
        saved=st.session_state.get("_saved_scope")
        if saved is None:
            saved=[next((n for n in names if sop.matches(pdfs[n])),names[0])]
        saved=[n for n in saved if n in pdfs]
        if st.session_state.get("exam_files")!=saved:
            st.session_state["exam_files"]=saved
        selected=st.multiselect("出题范围",names,key="exam_files",placeholder="选择一份或多份课件",on_change=remember_scope)
        a,b,c=st.columns([1,1,2])
        a.button("全选",on_click=pick_scope,args=(names,),disabled=len(selected)==len(names))
        b.button("清空",on_click=pick_scope,args=([],),disabled=not selected)
        c.caption(f"已选 {len(selected)} / {len(names)} 份")
        if not selected:
            st.info("请选择课件。")
            link("去资料管理","资料管理","课件管理","open_subject_docs")
            st.stop()
        paths=[pdfs[n] for n in selected]
        parts=tuple(root/"processed"/p.stem for p in paths)
        folder=parts if len(parts)>1 else parts[0]
        if len(paths)==1 and sop.matches(paths[0]):
            local=not ai_key() or st.radio("出题方式",["本地卡诺图","AI 按考点出题"],horizontal=True)=="本地卡诺图"
        if not local:
            missing=[p for p,f in zip(paths,parts) if not ((f/"knowledge.json").is_file() and (f/"chunks.json").is_file())]
            if missing:st.caption("待提取知识点　"+"、".join(p.name for p in missing))
            if not ai_key():
                st.info("已保留选择。请在侧栏「AI 设置」中启用 DeepSeek，再按所选课件出题。单选支持本地练习的卡诺图课件可免用 AI。")
                st.stop()
            if missing:
                st.info("仅处理上方待提取的课件。课件文本将发给 AI，可能产生费用。")
                if st.button(f"提取 {len(missing)} 份课件的知识点",type="primary"):
                    prepare_missing(missing)
                st.stop()
    else:
        st.info("请先上传本科目的课件，再选择出题范围。")
        link("去资料管理","资料管理","课件管理","open_subject_docs")
        st.stop()
    if local:
        st.caption("按已校对的课件例题改编，无需提取知识点。")
        if list((root/"past_papers").glob("*/questions.pdf")):
            items=sop.controls(_ExamControls(st),folder,allow_ai=False)
        else:
            items=sop.local_items(paths[0])
    else:
        difficulty=st.radio("难度",["easy","medium","hard","mixed"],format_func={"easy":"简单","medium":"中等","hard":"困难","mixed":"混合"}.get,horizontal=True)
        with st.expander("按课件限定考点与审题"):
            for part in (folder if isinstance(folder,tuple) else [folder]):
                filename=part.name+".pdf"
                try:
                    rows=json.loads((part/"knowledge.json").read_text(encoding="utf-8"))
                    rows=[r for r in rows if isinstance(r,dict) and r.get("source")==filename and r.get("topic") and r.get("page")]
                    if not rows:raise ValueError()
                except (OSError,ValueError,TypeError):
                    st.error(f"{filename} 没有可用知识点，请在资料管理中重新提取。")
                    st.stop()
                selected_topics=st.multiselect(filename,range(len(rows)),format_func=lambda i,rows=rows:f"P{rows[i]['page']} · {rows[i]['topic']}",key="topics_"+part.name,placeholder="全部考点")
                focus.extend(len(knowledge)+i for i in (selected_topics or range(len(rows))))
                knowledge.extend(rows)
            verify=st.checkbox("AI 再做一次并复核答案（增加用量）")
        st.caption("生成时将发送课件相关内容给 AI，并消耗额度。")
    st.subheader("题型与数量")
    counts={}
    cols=st.columns(2)
    for i,(label,kind) in enumerate(zip(["选择题","填空题","简答题","计算题"],["Multiple Choice","Fill in the Blank","Short Answer","Calculation"])):
        count=cols[i%2].number_input(label,0,20,[3,1,1,0][i],1,key="count_"+kind)
        if count:counts[kind]=count
    total=sum(counts.values())
    limit=min(20,min(len(sop._variants(x[0],x[1])) for x in items)*len(items)) if items else 20
    st.caption(f"共 {total} 题　·　不考的题型设为 0　·　本范围最多 {limit} 题")
    if not 1<=total<=limit:st.warning(f"请将总题数调整到 1 至 {limit} 题。")
    if isinstance(folder,tuple):
        if total<len(folder):
            st.warning(f"已选 {len(folder)} 份课件，每份至少 1 题，请增加题数或减少课件。")
            limit=0
        elif total<=limit:
            st.caption("按选择顺序轮流出题　" + "　·　".join(f"{p.name} {total//len(folder)+int(i<total%len(folder))} 题" for i,p in enumerate(folder)))
    return folder,knowledge,counts,items,difficulty,focus,verify,total,limit
