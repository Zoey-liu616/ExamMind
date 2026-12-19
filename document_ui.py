from accounts_bc import data_dir
import streamlit as st
from pathlib import Path
from document_processor import extract_pdf,create_chunks,save_chunks
import json
from embedding_service import generate_embeddings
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
    st.file_uploader("上传 PDF · 自动保存",type=["pdf"],accept_multiple_files=True,key=key,on_change=save_uploads,args=(key,))
    for msg in st.session_state.pop("_upload_messages",[]):st.warning(msg)
    folder=data_dir()/"uploads"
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
            with st.expander("AI 出题与问答准备",expanded=False):
                st.caption("提取时将课件文本发送给已配置的 AI，可能产生费用。")
                if st.button("提取知识点" if not ready else "继续或更新知识点",key="extract_"+pdf_file.name):
                    try:
                        if not parsed:
                            with st.spinner("正在读取 PDF……"):
                                chunks=create_chunks(extract_pdf(pdf_file))
                                if not chunks:raise ValueError("未找到文字，请使用文字版 PDF。")
                                save_chunks(pdf_file,chunks)
                        bar=st.progress(0,text="正在提取知识点")
                        def progress(i,total):
                            bar.progress(i/total,text=f"已处理 {i}/{total}")
                        generate_knowledge(pdf_file,batch_size=5,progress_callback=progress)
                        st.rerun()
                    except Exception as e:st.error(f"未完成提取。{e}")
                if st.button("建立问答索引",key="index_"+pdf_file.name):
                    try:
                        with st.spinner("首次使用需下载向量模型……"):
                            if not parsed:save_chunks(pdf_file,create_chunks(extract_pdf(pdf_file)))
                            generate_embeddings(pdf_file)
                        st.success("已建立索引，可前往「复习课件 → 课件问答」。")
                    except Exception:st.error("请检查 PDF 是否包含文字、模型是否能下载。")
