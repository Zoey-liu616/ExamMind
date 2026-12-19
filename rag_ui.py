from accounts import data_dir
import streamlit as st
from pathlib import Path
from rag_service import ask_question


def show_rag():
    st.header("智能问答")
    st.caption("基于你的课程资料，提供有据可查的回答")

    folder = (data_dir() / "uploads")

    pdf_files = [
        file for file in folder.glob("*.pdf")
        if ((data_dir() / "processed") / file.stem / "embeddings.npy").exists()
        and ((data_dir() / "processed") / file.stem / "chunks.json").exists()
    ]

    if not pdf_files:
        st.info("请先上传并解析课程资料")
        return

    selected_file = st.selectbox(
        "选择课程资料",
        pdf_files,
        format_func=lambda file: file.name
    )

    history_key = f"chat_{selected_file.name}"

    if history_key not in st.session_state:
        st.session_state[history_key] = []

    for message in st.session_state[history_key]:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

            if message["role"] == "assistant":
                with st.expander("查看参考资料"):
                    for result in message["results"]:
                        st.caption(
                            f"{result['source']} | 第{result['page']}页"
                        )
                        st.write(result["content"])

    from accounts import ai_key
    if not ai_key():
        st.info("需要为当前账号单独配置 AI 服务才能提问。")
        return
    query = st.chat_input("请输入你的问题……")

    if query and query.strip():
        st.session_state[history_key].append({
            "role": "user",
            "content": query
        })

        with st.chat_message("user"):
            st.markdown(query)

        with st.chat_message("assistant"):
            with st.spinner("正在检索课件并生成回答……"):
                try:
                    answer, results = ask_question(selected_file,query)
                except Exception:
                    st.error("问答服务暂不可用，请检查向量模型或 AI 配置。")
                    return

        st.session_state[history_key].append({
            "role": "assistant",
            "content": answer,
            "results": results
        })

        st.rerun()