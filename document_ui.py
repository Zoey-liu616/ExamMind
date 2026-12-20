from accounts_bc import data_dir
import streamlit as st
from pathlib import Path
import json
from embedding_service import prepare_text, MaterialError
from knowledge import generate_knowledge

def save_uploads(key):
    import pymupdf
    folder=data_dir()/"uploads"
    folder.mkdir(parents=True,exist_ok=True)
    messages=[]
    added=False
    selected=list(st.session_state.get("_saved_scope",[]))
    for upload in st.session_state.get(key,[]):
        name=upload.name
        if Path(name).name!=name or any(c in name for c in ("/",chr(92),":")) or not name.lower().endswith(".pdf") or not name[:-4].strip(" ."):
            messages.append("文件名无效")
            continue
        name=name[:-4]+".pdf"
        try:
            with pymupdf.open(stream=upload.getvalue(),filetype="pdf") as doc:
                if not doc.is_pdf or doc.needs_pass or not len(doc):raise ValueError()
            with (folder/name).open("xb") as out:
                out.write(upload.getbuffer())
        except FileExistsError:
            messages.append(f"{name} 已存在，未覆盖")
            continue
        except Exception:
            messages.append(f"{name} 未保存，请检查 PDF 是否有效且未加密")
            continue
        st.session_state.setdefault("_new_documents", []).append(name)
        added=True
        if name not in selected:selected.append(name)
    if added:st.session_state["_setup_exam"]=True
    st.session_state["_saved_scope"]=selected
    st.session_state["_upload_messages"]=messages
    st.session_state["_upload_rev"]=st.session_state.get("_upload_rev",0)+1

def change_selection(names):
    st.session_state["_saved_scope"]=list(names)

def toggle_file(name):
    selected=list(st.session_state.get("_saved_scope",[]))
    if name in selected:selected.remove(name)
    else:selected.append(name)
    change_selection(selected)

def open_exam(names):
    from navigation import go
    change_selection(names)
    st.session_state["_setup_exam"]=True
    go("组卷考试","自选题型")

def show_documents():
    st.title("资料管理")
    from subject_ui import controls
    from accounts_bc import ai_key
    subject=controls()
    key="upload_"+st.session_state["_subject"]+"_"+str(st.session_state.get("_upload_rev",0))
    with st.container(key="guide_pdf"):
        st.file_uploader("上传 PDF · 自动保存",type=["pdf"],accept_multiple_files=True,key=key,on_change=save_uploads,args=(key,))
    for msg in st.session_state.pop("_upload_messages",[]):st.warning(msg)
    folder=data_dir()/"uploads"
    for name in st.session_state.pop("_new_documents", []):
        try:
            with st.spinner("正在读取课件文字……"):
                prepare_text(folder/name)
        except MaterialError as exc:
            st.warning(str(exc))
    pdf_files=sorted(folder.glob("*.pdf"))
    names=[p.name for p in pdf_files]
    if not names:
        st.caption("上传后，课件会出现在这里。")
        return
    selected=[n for n in st.session_state.get("_saved_scope",[]) if n in names]
    a,b,c=st.columns([1,1,2.4])
    a.button("全选",on_click=change_selection,args=(names,),disabled=len(names)==len(selected),width="stretch")
    b.button("清空",on_click=change_selection,args=([],),disabled=not selected,width="stretch")
    c.button(f"用所选课件组卷（{len(selected)}）",on_click=open_exam,args=(selected,),disabled=not selected,type="primary",width="stretch")
    for pdf_file in pdf_files:
        with st.container(border=True):
            a,b=st.columns([3,1])
            key="doc_"+pdf_file.name
            st.session_state[key]=pdf_file.name in selected
            a.checkbox(pdf_file.name,key=key,on_change=toggle_file,args=(pdf_file.name,))
            def open_book(p=pdf_file):
                from navigation import go
                go("复习课件","阅读原页")
                st.session_state["reader_pdf"]=p
            b.button("阅读",key="read_"+pdf_file.name,on_click=open_book,type="tertiary")
            if not ai_key():continue
            proc=data_dir()/"processed"/pdf_file.stem
            parsed=(proc/"chunks.json").is_file()
            ready=(proc/"knowledge.json").is_file() and parsed
            st.caption(("已提取知识点" if ready else "尚未提取知识点") +
                       (" · 可检索" if (proc/"embeddings.npy").is_file() else " · 首次查询时自动准备检索"))
            with st.expander("更新知识点" if ready else "准备知识点"):
                st.caption("用于速记与出题。提取会发送课件文字给 AI 并消耗额度。")
                if st.button("继续或更新知识点" if ready else "提取知识点",key="extract_"+pdf_file.name):
                    try:
                        prepare_text(pdf_file)
                        bar=st.progress(0,text="正在提取知识点")
                        def progress(i,total):
                            bar.progress(i/total,text=f"已处理 {i}/{total}")
                        generate_knowledge(pdf_file,batch_size=5,progress_callback=progress)
                        st.rerun()
                    except MaterialError as exc:
                        st.warning(str(exc))
                    except Exception:
                        st.error("提取未完成，请检查 AI 设置后重试。")
