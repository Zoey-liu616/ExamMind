import streamlit as st
import re
from wrong_questions import add_wrong_question



from wrong_questions import(
    load_wrong_questions,
    mark_as_mastered,
    delete_wrong_question
)
@st.dialog("确认删除")
def confirm_delete(wrong_id):
    st.warning("确定要删除这道错题吗？删除后将无法恢复。")

    col1, col2 = st.columns(2)

    if col1.button("取消", width="stretch"):
        st.rerun()

    if col2.button(
        "确认删除",
        type="primary",
        width="stretch"
    ):
        delete_wrong_question(wrong_id)
        st.rerun()

def show_wrong_book():

    st.header("📕 我的错题本")
    st.caption("记录学习过程中的错误，针对薄弱知识点进行复习")

    wrong_questions=load_wrong_questions()

    total=len(wrong_questions)

    mastered=sum(
        1 for item in wrong_questions
        if item["status"]=="已掌握"
    )
    unmastered = total - mastered

    col1, col2, col3 = st.columns(3)

    col1.metric("错题总数", total)
    col2.metric("未掌握", unmastered)
    col3.metric("已掌握", mastered)

    st.divider()

    selected_status = st.radio(
        "筛选错题",
        ["全部", "未掌握", "已掌握"],
        horizontal=True
    )

    filtered_questions = [
        item for item in wrong_questions
        if selected_status == "全部"
        or item["status"] == selected_status
    ]

    if not filtered_questions:
        st.info("当前没有符合条件的错题。")
        return

    for item in filtered_questions:

        wrong_id = item["wrong_id"]

        with st.container(border=True):

            st.caption(
                f"{item['type']} | {item['difficulty']}"
            )

            st.markdown(item["question"])

            options = []
            for index, option in enumerate(item.get("options") or []):
                option = re.sub(r"^\s*[A-Z][.)、:：]\s*", "", option)
                options.append(f"{chr(65 + index)}. {option}")

            retry_key = f"retry_{wrong_id}"
            result_key = f"retry_result_{wrong_id}"

            from grading import grade,YES,NO
            if options:
                retry_answer=st.radio("重新练习",options,index=None,key=retry_key)
            elif item["type"]=="Fill in the Blank":
                retry_answer=st.text_input("重新填写答案",key=retry_key)
            else:
                retry_answer=st.text_area("重新作答",key=retry_key)
            if st.button("检查答案",key="check_"+wrong_id,disabled=not retry_answer):
                result=grade(item,retry_answer)
                if result==YES:st.success("回答正确")
                elif result==NO:st.error("再试一次，或展开参考答案查看步骤。")
                else:st.info("请展开参考答案，自行核对。")
            st.caption(
                f"错误次数：{item['wrong_count']} 次"
                f" | 状态：{item['status']}"
            )

            with st.expander("查看上次作答"):
                st.write(item.get("user_answer") or "未作答")

            with st.expander("查看正确答案及解析"):

                st.success(f"正确答案：{item['answer']}")

                st.markdown(item["explanation"])

                st.caption(f"知识点：{item['topic']}")

                st.caption(
                    f"来源：{item['source']} 第 {item['page']} 页"
                )

            col1, col2 = st.columns(2)

            if col1.button(
                "标记为已掌握",
                key=f"master_{wrong_id}",
                disabled=item["status"] == "已掌握"
            ):
                mark_as_mastered(wrong_id)
                st.rerun()

            if col2.button(
                "删除错题",
                key=f"delete_{wrong_id}"
            ):
                confirm_delete(wrong_id)