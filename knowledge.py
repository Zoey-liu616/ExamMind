from accounts_bc import data_dir
import json 
from llm_test import generate_answer
from pathlib import Path
import hashlib

def extract_batch(batch):
    context = ""

    for index, chunk in enumerate(batch):
        context += f"""
片段编号：{index}
课件名称：{chunk['source']}
页码：{chunk['page']}
内容：{chunk['content']}
"""
    prompt = f"""
你是一名专业的大学课程辅导教师。

请从以下多个课件片段中提取具有学习和考试价值的知识点。

【课件内容】
{context}

提取要求：
1. 严格依据课件内容，不得编造。
2. 提取核心概念、公式、定理、计算方法和解题步骤。
3. 忽略目录、标题和无关信息。
4. 合并重复知识点。
5. 知识点名称使用英文，讲解使用中文。
6. 保留对应的课件原文。
7. 每个知识点必须标注其主要来源片段编号。
8. 如果没有有效知识点，返回空列表 []。

每个知识点必须包含以下字段：

topic：英文知识点名称
explanation：中文知识点讲解
key_points：核心要点列表
question_types：适合生成的题型列表
original_text：课件原文
chunk_index：来源片段编号，必须为整数

严格返回 JSON 列表，不要输出 Markdown 或其他文字。
"""

    return generate_answer(prompt) 
  
def extract_knowledge(chunk):
    text=chunk["content"]
    prompt = f"""
你是一名专业的大学课程辅导教师，请根据提供的课件内容判断所属学科。

请从以下英文课件中提取具有学习和考试价值的核心知识点。

提取范围：
1. 核心概念与定义。
2. 重要公式与定理。
3. 计算方法与解题步骤。
4. 逻辑关系与运算规则。
5. 容易混淆或出错的知识点。

课件内容：
{text}

要求：
1. 严格依据课件内容，不得编造知识点。
2. 知识点名称使用英文。
3. 知识点讲解使用中文。
4. 保留对应的英文原文。
5. 忽略目录、标题和无关信息。
6. 如果没有有效知识点，返回空列表 []。

每个知识点必须包含以下字段：

topic：英文知识点名称
explanation：中文知识点讲解
key_points：核心要点列表
question_types：适合生成的题型列表
original_text：对应的英文课件原文

严格返回 JSON 列表，不要输出 Markdown 或其他文字。
"""
    return generate_answer(prompt)



def generate_knowledge(file_path, 
                       batch_size=5,
                    max_batches=None,
                    progress_callback=None
                         ):
    folder = (data_dir() / "processed") / Path(file_path).stem

    with open(folder / "chunks.json", encoding="utf-8") as file:
        all_chunks = json.load(file)

    checkpoint_path = folder / "knowledge_checkpoint.json"
    knowledge_path = folder / "knowledge.json"

    fingerprint = hashlib.sha256(
        json.dumps(all_chunks, ensure_ascii=False).encode("utf-8")
    ).hexdigest()

    all_knowledge = []
    start_index = 0

    if checkpoint_path.exists():
        with open(checkpoint_path, encoding="utf-8") as file:
            checkpoint = json.load(file)

        if checkpoint["fingerprint"] == fingerprint:
            all_knowledge = checkpoint["knowledge"]
            start_index = checkpoint["next_index"]

            print(f"发现历史进度，从第{start_index + 1}个片段继续")
    if not all_chunks:
        raise ValueError("课件没有可提取的文本")

    if progress_callback is not None:
        progress_callback(start_index,len(all_chunks))
    seen_topics = {
        item["topic"].strip().lower()
        for item in all_knowledge
    }

    for count, i in enumerate(
        range(start_index, len(all_chunks), batch_size)
    ):
        if max_batches is not None and count >= max_batches:
            break

        batch = all_chunks[i:i + batch_size]

        print(f"正在处理第{i + 1}～{i + len(batch)}个片段")

        try:
            response = extract_batch(batch)
            knowledge = json.loads(response)

            if not isinstance(knowledge, list):
                raise ValueError("返回格式错误")

            new_items = []
            new_topics = set()

            for item in knowledge:
                index = item["chunk_index"]

                if type(index) is not int or not 0 <= index < len(batch):
                    raise ValueError("片段编号错误")

                topic = item["topic"].strip().lower()

                if not topic or topic in seen_topics or topic in new_topics:
                    continue

                item["source"] = batch[index]["source"]
                item["page"] = batch[index]["page"]

                new_topics.add(topic)
                new_items.append(item)

        except Exception as e:
            print("本批次提取失败：", e)
            print("已保留之前的进度")
            raise

        all_knowledge.extend(new_items)
        seen_topics.update(new_topics)

        next_index = i + len(batch)

        checkpoint = {
            "fingerprint": fingerprint,
            "next_index": next_index,
            "knowledge": all_knowledge
        }

        temp_path = folder / "knowledge_checkpoint.tmp"

        with open(temp_path, "w", encoding="utf-8") as file:
            json.dump(checkpoint, file, ensure_ascii=False, indent=4)

        temp_path.replace(checkpoint_path)

        start_index = next_index

        print(f"进度已保存：{next_index}/{len(all_chunks)}")
        if progress_callback is not None:
            progress_callback(next_index,len(all_chunks))

    if start_index == len(all_chunks):
        with open(knowledge_path, "w", encoding="utf-8") as file:
            json.dump(all_knowledge, file, ensure_ascii=False, indent=4)

        print("全部知识点提取完成！")

    return all_knowledge

