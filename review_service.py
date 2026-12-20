from accounts import data_dir
import json
from pathlib import Path
from embedding_service import search_chunks, MaterialError, prepare_text
from llm_test import generate_answer

def generate_review_card(file_path,item):

    topic=item["topic"]

    queries = [
        topic,
        f"{topic} rules and conditions",
        f"{topic} steps and worked examples",
        f"{topic} restrictions and special cases"
    ]

    results=[]
    seen_contents=set()

    for query in queries:
        try:
            chunks=search_chunks(file_path,query,top_k=3)
        except MaterialError:
            # When the model is offline, use only the point's own PDF page.
            page = str(item["page"])
            same_page = [c for c in prepare_text(file_path) if str(c["page"]) == page]
            if not same_page:
                raise
            results = same_page[:12]
            break

        for chunk in chunks:
            content=chunk["content"]

            if content in seen_contents:
                continue
            seen_contents.add(content)
            results.append(chunk)

    context=""

    for result in results:
        context+=f"""
来源：{result['source']}
页码：{result['page']}
原文：{result['content']}
"""
    prompt = f"""
你是一名擅长帮助大学生进行期末考试复习的教师。

请根据课件原文制作一张高质量的考前复习卡片。

当前知识点：
{topic}

参考课件：
{context}

【核心要求】

1. 只保留具有考试价值的知识。
2. 禁止使用“课件指出”“此前学习了”
   “本节介绍了”等无实际复习价值的表达。
3. 禁止将课程引言、目录和学习目标作为知识点。
4. 直接解释概念是什么、怎么用、如何解题。
5. 专业术语保留英文，解释使用中文。
6. 内容精简，避免重复。
7. 所有知识必须有课件原文依据。
8. 如果资料不足，不得编造内容。
9. 数学公式使用美元符号包裹的 LaTeX 格式。
10. 知识点标题简洁，避免使用完整的长句。
11. 除非课程明确考查，否则忽略发明历史、
    人物姓名、年份等背景信息。
12. 中文表达必须自然流畅，专业术语首次出现时
    使用中文（English）的形式，禁止生硬中英混杂。
13. 优先提取能够直接用于解题的知识。
14. 易错易混点应聚焦实际解题错误，
    不要为了凑数量而编写无意义的错误观点。
15. 如果课件提供了具体操作步骤，
    应优先展示操作步骤而非抽象概念描述。

【考前速记模式】

生成以下内容：
- 一句话概括，不超过60个汉字。
- 最多5条必记知识。
- 重要公式及适用条件。
- 易错易混点，包含错误理解和正确理解。
【记忆口诀要求】

【考试速记要求】

请站在一个即将参加期末考试的大学生的角度，
思考这个知识点在实际做题时，最容易忘记什么。

优先提取以下内容：
1. 必须记住的数字、数量限制和取值范围。
2. 公式的使用条件及适用范围。
3. 容易记反的对应关系。
4. 判断题中容易出错的特殊情况。
5. 做题时必须遵守的操作规则。
6. 容易混淆的概念之间的区别。

如果有合适的口诀，可以使用口诀。
如果没有，直接列出具体的速记规则。

禁止为了押韵而省略关键条件。
禁止使用抽象总结代替具体知识。
禁止将历史背景作为速记重点。
禁止强行编写口诀。

例如：
卡诺图分组：每组必须为2的幂次个格子，
即1、2、4、8、16……，且必须组成矩形。

SOP：圈1，不变变量中1取原、0取反。
POS：圈0，不变变量中0取原、1取反。

以上仅作为表达方式示例，实际内容必须依据课件。

将最终速记内容保存到memory_tip字段中。

风格示例（仅参考表达形式）：
- 变化消去，不变保留。
- 长杠变短杠，开口变方向。

【主动回忆模式】

围绕该知识点设计一道能够检验理解程度的问题。
问题使用英文，答案和解析使用中文。
问题不能直接透露答案。

【输出要求】

严格返回一个JSON对象，包含以下字段：

title：简洁的英文标题
chinese_title：中文标题
summary：一句话记忆
key_points：必记知识列表
formulas：重要公式列表
mistakes：易错点列表，每项包含wrong和correct字段
memory_tip：记忆口诀
recall_question：英文自测问题
recall_answer：中文参考答案
pages：依据的课件页码列表
is_useful：是否具有独立复习价值，布尔值

没有对应内容时，列表返回空列表，
字符串返回空字符串。
如果无法提取有效考点，is_useful返回false。

不要输出Markdown代码块或其他额外文字。

【数学公式要求】
1. 所有数学公式必须使用 LaTeX 格式。
2. 行内公式必须使用 $...$ 包裹。
3. 独立公式必须使用 $$...$$ 包裹。
4. 禁止输出未被美元符号包裹的 LaTeX 命令。
5. 禁止使用反斜杠圆括号作为公式分隔符。
6. JSON 中的反斜杠必须正确转义。
7. 核心考点、易错易混、记忆口诀、自测题及答案
   中的数学公式均必须遵守以上规则。
"""

    response = generate_answer(prompt)

    card = json.loads(response)

    if not isinstance(card, dict):
        raise ValueError("复习卡片格式错误")

    return card   
def get_review_card(file_path, item,refresh=False):

    folder = (data_dir() / "processed") / Path(file_path).stem

    cache_path = folder / "review_cards.json"

    key = f"{item['topic']}_{item['page']}"

    # 如果缓存文件存在，读取之前生成的卡片
    if cache_path.exists():
        with open(cache_path, encoding="utf-8") as file:
            cards = json.load(file)
    else:
        cards = {}

    if key in cards and not refresh:
        print("使用已有复习卡片")
        return cards[key]

    print("正在生成新的复习卡片")
    card = generate_review_card(file_path, item)

  
    cards[key] = card
    with open(cache_path, "w", encoding="utf-8") as file:
        json.dump(cards, file, ensure_ascii=False, indent=4)

    return card
def load_mastery(file_path):
    folder=(data_dir() / "processed")/Path(file_path).stem
    mastery_path=folder/"mastery.json"

    if not mastery_path.exists():
        return{}

    with open(mastery_path,"r",encoding="utf-8")as file:
        return json.load(file)

def update_mastery(file_path, item, status):

    folder = (data_dir() / "processed") / Path(file_path).stem

    folder.mkdir(parents=True, exist_ok=True)

    mastery_path = folder / "mastery.json"

    mastery = load_mastery(file_path)

    key = f"{item['topic']}_{item['page']}"

    mastery[key] = status

   
    with open(mastery_path, "w", encoding="utf-8") as file:
        json.dump(mastery, file, ensure_ascii=False, indent=4)
