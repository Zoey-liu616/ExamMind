from embedding_service import MaterialError
from accounts import data_dir
import streamlit as st
import json
from pathlib import Path
from review_service import (
    get_review_card,
    load_mastery,
    update_mastery
)
import re


def format_math(text):
    if not isinstance(text,str):
        return str(text)
    
    text = re.sub(
        r"\\\((.*?)\\\)",
        lambda m: "$" + m.group(1).strip() + "$",
        text,
        flags=re.DOTALL
    )
    text = re.sub(
        r"\\\[(.*?)\\\]",
        lambda m: "\n$$\n" + m.group(1).strip() + "\n$$\n",
        text,
        flags=re.DOTALL
    )
    text = re.sub(
        r"\(([^()$]*\\[a-zA-Z]+[^()$]*)\)",
        lambda m: "$" + m.group(1).strip() + "$",
        text
    )
    return text
def show_review():
    st.header("知识点速记" )
    st.caption("快速回顾核心知识点，巩固薄弱环节")

    folder=(data_dir() / "processed")

    courses=[
        course for course in folder.glob("*")
        if course.is_dir()
        and(course/"knowledge.json").exists()
    ]

    if not courses:
        st.info("请先完成课程知识点提取")
        return

    selected_course=st.selectbox(
        "选择课程资料",
        courses,
        format_func=lambda course: course.name,
        key="review_course" 
    )

    with open(
        selected_course / "knowledge.json",
        encoding="utf-8"
    ) as file:
        knowledge = json.load(file)

    if not knowledge:
        st.warning("当前课件暂无知识点")
        return

    st.caption(f"共收录 {len(knowledge)} 个知识点")

        
    file_path = (data_dir() / "uploads") / knowledge[0]["source"]
    mastery = load_mastery(file_path)


    mastered_count = 0
    unmastered_count = 0
    unreviewed_count = 0

    for point in knowledge:

        key = f"{point['topic']}_{point['page']}"

        status = mastery.get(key, "未复习")

        if status == "已掌握":
            mastered_count += 1

        elif status == "未掌握":
            unmastered_count += 1

        else:
            unreviewed_count += 1

    col1, col2, col3 = st.columns(3)

    col1.metric("✅ 已掌握", mastered_count)
    col2.metric("📌 未掌握", unmastered_count)
    col3.metric("📖 未复习", unreviewed_count)

    filter_mode = st.radio(
        "筛选知识点",
        ["全部", "未掌握", "已掌握", "未复习"],
        horizontal=True
    )

    filtered_knowledge = []

    for point in knowledge:

        key = f"{point['topic']}_{point['page']}"

        status = mastery.get(key, "未复习")

        if filter_mode == "全部" or status == filter_mode:

            filtered_knowledge.append(point)

    if not filtered_knowledge:
        st.info("当前筛选条件下暂无知识点")
        return 

    knowledge = filtered_knowledge

    index_key = f"review_index_{selected_course.name}_{filter_mode}"

    if index_key not in st.session_state:
        st.session_state[index_key] = 0

    st.session_state[index_key] = min(
        st.session_state[index_key],
        len(knowledge) - 1
    )

    index = st.session_state[index_key]

    item = knowledge[index]
            
    st.progress(
        (index+1)/len(knowledge),
        text=f"当前知识点：{index+1}/{len(knowledge)}"
    )
    mode = st.radio(
        "复习模式",
        ["考前速记", "主动回忆"],
        horizontal=True
    )

 
    refresh=st.button( 
         "🔄 重新生成卡片",
        key=f"refresh_{selected_course.name}_{index}"

    )
    try:
        with st.spinner("正在准备复习卡片，首次检索需加载模型……"):
            card = get_review_card(file_path, item,refresh=refresh)

    except MaterialError as exc:
        st.warning(str(exc))
        card = None
    except Exception:
        st.error("卡片未生成，请检查 AI 设置后重试。")
        card = None

    if card and card.get("is_useful"):

        with st.container(border=True):

            if mode == "考前速记":

                st.subheader(card["title"])
                st.caption(card["chinese_title"])

                st.info(card["summary"])

                st.markdown("#### 📌 核心考点")

                for point in card["key_points"]:
                    st.markdown(f"- {point}")

                if card["formulas"]:
                    st.markdown("#### 📐 重要公式")

                    for formula in card["formulas"]:
                    
                        st.markdown(format_math(formula))

                if card["mistakes"]:
                    st.markdown("#### ⚠️ 易错易混")

                    mistakes = []

                    for mistake in card["mistakes"]:
                        mistakes.append({
                            "❌ 错误理解": mistake["wrong"],
                            "✅ 正确理解": mistake["correct"]
                        })

                    st.table(mistakes)

                if card["memory_tip"]:
                    st.success(
                        f"💡 记忆口诀：{card['memory_tip']}"
                    )

            else:
                st.markdown("#### 🧠 尝试回忆")

                st.markdown(format_math(card["recall_question"]))

                st.caption("先独立思考，再查看参考答案")

                with st.expander("查看参考答案"):
                    st.markdown(format_math(card["recall_answer"]))

            pages = "、".join(
                str(page) for page in card["pages"]
            )

            st.caption(
                f"来源：{item['source']} | 第{pages}页"
            )

    elif card:
        st.info("当前片段缺少有效考点，请查看下一张。")
       
    if card and card.get("is_useful"):

       
        current_key = f"{item['topic']}_{item['page']}"

        
        current_status = mastery.get(current_key, "未复习")

       
        st.caption(f"当前掌握状态：{current_status}")

       
        left, right = st.columns(2)

        with left:
            if st.button(
                "📌 未掌握",
                width="stretch"
            ):
             
                update_mastery(file_path, item, "未掌握")

              
                st.rerun()

        with right:
         
            if st.button(
                "✅ 已掌握",
                width="stretch"
            ):
           
                update_mastery(file_path, item, "已掌握")

            
                st.rerun()

  
    st.divider()
    col1, col2 = st.columns(2)

    with col1:
        if st.button(
            "← 上一个",
            disabled=index == 0,
            width="stretch"
        ):
            st.session_state[index_key] -= 1
            st.rerun()

    with col2:
        if st.button(
            "下一个 →",
            disabled=index == len(knowledge) - 1,
            width="stretch"
        ):
            st.session_state[index_key] += 1
            st.rerun()
