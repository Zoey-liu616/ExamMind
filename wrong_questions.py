from accounts import data_dir
import json
import os
import uuid#生成唯一标识符的模块


def load_wrong_questions():
    if not os.path.exists((data_dir() / "wrong_questions.json")):
        return[]

    with open((data_dir() / "wrong_questions.json"),"r",encoding="utf-8")as file:
        return json.load(file)
def save_wrong_questions(wrong_questions):
    path=data_dir()/"wrong_questions.json"
    tmp=path.with_suffix("."+uuid.uuid4().hex+".tmp")
    try:
        with tmp.open("x",encoding="utf-8") as f:
            json.dump(wrong_questions,f,ensure_ascii=False,indent=4)
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)

def add_wrong_question(item, user_answer):    
    wrong_questions = load_wrong_questions()

    for question in wrong_questions:
        if question["question"] == item["question"] and question.get("source")==item.get("source"):
            question["wrong_count"] += 1
            question["user_answer"] = user_answer
            question["status"] = "未掌握"
            save_wrong_questions(wrong_questions)
            return

    wrong_item = item.copy()
    wrong_item["wrong_id"] = str(uuid.uuid4())
    wrong_item["user_answer"] = user_answer
    wrong_item["wrong_count"] = 1
    wrong_item["status"] = "未掌握"

    wrong_questions.append(wrong_item)
    save_wrong_questions(wrong_questions)   

def mark_as_mastered(wrong_id):
    wrong_questions = load_wrong_questions()

    for question in wrong_questions:
        if question["wrong_id"] == wrong_id:
            question["status"] = "已掌握"
            break

    save_wrong_questions(wrong_questions)

def delete_wrong_question(wrong_id):
    wrong_questions = load_wrong_questions()

    wrong_questions = [
        question for question in wrong_questions
        if question["wrong_id"] != wrong_id
    ]

    save_wrong_questions(wrong_questions)
    