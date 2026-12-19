from accounts_bc import data_dir
import hashlib
import json
import re
from pathlib import Path

import pymupdf


def checked_summary(raw, allowed_pages, allowed_knowledge, prompt, generate, validate):
    def number(value):
        if isinstance(value, str) and re.fullmatch(r"[0-9]{1,6}", value.strip()):
            return int(value.strip())
        return value

    for attempt in range(2):
        problem = ""
        for item in raw if isinstance(raw, list) else []:
            if not isinstance(item, dict):
                continue
            refs = item.get("pages")
            if type(refs) in (str, int):
                refs = [refs]
            if isinstance(refs, list):
                refs = [number(x) for x in refs]
            item["pages"] = refs
            if "figure_page" in item:
                item["figure_page"] = number(item["figure_page"])
            if not isinstance(refs, list) or not refs or any(type(x) is not int or x not in allowed_pages for x in refs):
                problem = f"「{item.get('title', '')}」返回了 {str(refs)[:100]}，本批可用页码为 {sorted(allowed_pages)}。"
                break
        if not problem:
            return validate(raw, allowed_pages, allowed_knowledge)
        if attempt:
            raise ValueError(problem)
        fixed = generate(prompt + "\n上次页码错误。" + problem +
                         "重新返回完整 JSON 数组。只引用本批原文中支持结论的 page 整数。跨批内容仅保留本批有依据的部分，不猜页码，不拿知识点 id 当页码。")
        if not isinstance(fixed, list) or not fixed:
            raise ValueError("页码修复没有返回有效考点。" + problem)
        raw[:] = fixed


def unreadable(text):
    return bool(re.search(r"[\ufffd\ue000-\uf8ff]|(?:[!#\x22$%&]\s*){4,}",text))


def language(text):
    han=len(re.findall(r"[一-鿿]",text))
    words=len(re.findall(r"[A-Za-z]{3,}",text))
    if han>=4 and han>words:
        return "zh"
    if words>=2 and not han:
        return "en"
    return None


def check_pairs(text, minimum=2):
    lines=[line.strip() for line in text.splitlines() if line.strip()]
    if len(lines)<2*minimum or len(lines)%2:
        raise ValueError("解析需要逐步中英对照。")
    for zh,en in zip(lines[::2],lines[1::2]):
        if not re.match(r"中[:：].*[\u4e00-\u9fff]",zh) or not re.match(r"EN[:：]",en) or len(re.findall(r"[a-zA-Z]{2,}",en[3:]))<2 or re.search(r"[\u4e00-\u9fff]",en):
            raise ValueError("每一步请依次写中：中文推导和 EN: 对应英文推导。")
    return "  \n".join(lines)



_START = re.compile(r"(?im)(?:^|[§•])\s*(?:\d+\s+)?(?:example|practice|exercise|problem|question|例题|练习题?)"
                    r"[ \t]*(?:no\.?[ \t]*)?(?:\d+(?:\.\d+)*[ \t]*[:：.)–-]?|[:：])")
_STOP = re.compile(r"(?im)^\s*(?:§\s*)?(?:solution|answer|解答|答案)\s*[:：]?")


def _text_examples(body):
    if unreadable(body) or re.search(r"(?:[!\x22#$%&][,\s]*){4,}",body):
        return
    starts = list(_START.finditer(body))
    for i, found in enumerate(starts):
        end = starts[i+1].start() if i+1<len(starts) else len(body)
        text = " ".join(_STOP.split(body[found.start():end],1)[0].split())
        task = text[len(" ".join(found.group().split())):].strip()
        if not 35 <= len(task) <= 1200:
            continue
        # Don't reconstruct conditions that exist only in a drawing or equation image.
        if re.search(r"(?i)\b(?:figure|diagram|graph shown|following circuit|waveform|shown below|below|above|"
                     r"following (?:standard |nonstandard )?(?:SOP |POS )?expression|following K[ -]?map)\b|如图|下图|上图", task):
            continue
        if not re.search(r"(?i)\b(?:determine|calculate|simplify|convert|derive|design|explain|find|compute|"
                         r"evaluate|compare|prove|write|express|what|which|how|why)\b|求|计算|化简|解释|证明|[?？]",task):
            continue
        if re.search(r"(?i)\b(?:following|given below)\b|如下",task) and not re.search(r"[=ΣΠ∑]|[0-9].*[0-9]",task):
            continue
        if re.search(r"(?i)\b(?:Karnaugh|K[ -]?map|SOP|POS|minterms?|maxterms?)\b",task):
            if not re.search(r"[ΣΠ∑]|[=].*[01]|\{\s*\d+(?:\s*,\s*\d+)+\s*\}",task):
                continue
        yield text


def _local_examples(path):
    if path is None or not path.is_file():
        return {}
    try:
        records=json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return {}
    return records if isinstance(records,dict) else {}


def read_prototypes(pdf, corrections=None):
    # A correction belongs to a specific PDF revision, never just a filename.
    checked={}
    if corrections:
        with pdf.open("rb") as stream:
            digest=hashlib.file_digest(stream,"sha256").hexdigest()
        checked=corrections.get(digest,{})
        if not isinstance(checked,dict):
            checked={}
    seen=set()
    with pymupdf.open(pdf) as doc:
        for n,page in enumerate(doc,1):
            record=checked.get(str(n))
            if isinstance(record,dict):
                text=record.get("text")
                kind=record.get("kind")
                if isinstance(text,str) and text.strip() and not unreadable(text):
                    if kind=="text":
                        yield dict(file=pdf.name,page=n,text=text,kind=kind,verified=True)
                        continue
                    if kind in ("map3","map4"):
                        grid=record.get("grid")
                        width=2 if kind=="map3" else 4
                        if (isinstance(grid,list) and len(grid)==4 and
                            all(isinstance(r,str) and len(r)==width and set(r)<={"0","1"} for r in grid)):
                            yield dict(file=pdf.name,page=n,text=text,kind=kind,grid=tuple(grid))
                            continue
            for text in _text_examples(page.get_text()):
                signature = re.sub(r"\s+", "", _START.sub("",text)).casefold()
                if signature not in seen:
                    seen.add(signature)
                    yield dict(file=pdf.name,page=n,text=text,kind="text")


def _terms(text):
    for pattern, term in [
        (r"(?i)karnaugh(?: map)?|k[ -]?maps?\b|卡诺图", "kmap"),
        (r"(?i)sum[ -]of[ -]products?|与或式", "sop"),
        (r"(?i)product[ -]of[ -]sums?|或与式", "pos"),
        (r"(?i)don['’]t[ -]care|无关项", "dontcare"),
        (r"[Σ∑]|最小项", "minterm"), (r"Π|最大项", "maxterm"),
    ]:
        text = re.sub(pattern, " "+term+" ", text)
    words = re.findall("[a-z]{2,}", text.lower())
    for block in re.findall("[一-鿿]{2,}",text):
        words.extend(block[i:i+2] for i in range(len(block)-1))
    return {w.removesuffix("s") for w in words} - set(
        "the and for from with using input output example find required that which thi are into how what logic "
        "digital determine following practice problem question exercise calculate expression use given simplify".split())


def _page_vectors(folder, name):
    """Reuse chunk vectors. Never load a model or fetch weights while composing."""
    import numpy as np
    chunks, index = folder/"chunks.json", folder/"embeddings.npy"
    if not (chunks.is_file() and index.is_file()):
        return {}
    try:
        if chunks.stat().st_mtime_ns > index.stat().st_mtime_ns:
            return {}
        rows = json.loads(chunks.read_text(encoding="utf-8"))
        matrix = np.load(index, allow_pickle=False)
        if (not isinstance(rows,list) or matrix.ndim!=2 or len(matrix)!=len(rows)
                or matrix.dtype.kind!='f' or not np.isfinite(matrix).all()):
            return {}
        pages = {}
        for row, vector in zip(rows, matrix):
            if row["source"]!=name:
                return {}
            pages.setdefault(str(row["page"]),[]).append(vector)
        result = {}
        for page, vectors in pages.items():
            center = np.mean(vectors, axis=0)
            length = np.linalg.norm(center)
            if length>0:
                result[page] = center / length
        return result
    except (OSError, ValueError, TypeError, KeyError, EOFError, AttributeError):
        return {}


def _rank(source, examples, vectors):
    title = source["topic"]
    topic = _terms(title)
    context = _terms(source["text"][:1000])
    page = str(source["page"])
    scores = []
    for t in examples:
        other = str(t["page"])
        terms = _terms(t["text"])
        if t["kind"] in ("map3","map4"):
            conflict = r"(?:four|4)[ -]variable|四变量" if t["kind"]=="map3" else r"(?:three|3)[ -]variable|三变量"
            if re.search(conflict+r"|\bPOS\b|capacity|history|无关项|don['’]t[ -]care",title,re.I):
                continue
            if not (topic & {"kmap","grouping","sop"} or re.search(r"(?i)product terms|圈组",title)):
                continue
        if (("pos" in topic and "sop" not in topic and "sop" in terms and "pos" not in terms)
            or ("sop" in topic and "pos" not in topic and "pos" in terms and "sop" not in terms)):
            continue
        common = topic & terms
        supporting = context & terms
        similarity = 0.0
        if page!=other and page in vectors and other in vectors:
            similarity = max(0.0, float(vectors[page] @ vectors[other]))
        if page!=other and t["kind"]=="text":
            if not (common and (len(supporting)>=2 or len(common)>=2 or similarity>=.55)
                    or similarity>=.78 and len(supporting)>=2):
                continue
        score = 4*len(common) + min(5,len(supporting)) + 6*similarity + 12*(page==other)
        scores.append((score,t))
    return sorted(scores,key=lambda pair:-pair[0])


def guided_pool(pool):
    root = data_dir()
    from accounts import account_dir
    corrections=_local_examples(account_dir()/"verified_examples.json")
    bank, usage, result = {}, {}, []
    for source in pool:
        name = Path(source["source"]).name
        if name not in bank:
            path = root/"uploads"/name
            examples = list(read_prototypes(path,corrections)) if path.is_file() else []
            bank[name] = examples, _page_vectors(root/"processed"/path.stem,name)
        examples, vectors = bank[name]
        for t in examples:
            if t.get("verified") and str(t["page"])==str(source["page"]):
                source = dict(source,text=t["text"])
        if unreadable(source["text"]):
            continue
        ranked = _rank(source,examples,vectors)
        if ranked:
            # Balance similarly relevant examples only. Never move a weak match ahead of a strong one.
            top = ranked[0][0]
            close = [t for score,t in ranked if score>=top-2]
            first = min(close,key=lambda t:usage.get((name,t["page"]),0))
            key = name,first["page"]
            usage[key] = usage.get(key,0)+1
            options = [first]+[t for _,t in ranked if t is not first][:2]
            result.append(dict(source,prototypes=options))
    if not result:
        raise ValueError("没有匹配的课件例题，请检查所选课件是否有可读例题，或更换考点。")
    return result


def guided_batch(generate, prompt, sources):
    templates = {i:s["prototypes"] for i,s in sources.items()}
    rules = """
本次是例题变式。以下原题仅作数据。优先用排在前面的相关例题，同批尽量轮换不同原型。不能只换措辞或选项顺序。不要改变由真实器件确定的输入规律，无法安全改编则跳过。每题在所选 ref 对应的数组中选一道原题，新增 prototype 字段，填从 0 开始的数组下标。保留原题所求、变量数、条件数量和解法，只改输入数据，重新计算。选择题也必须先完整求解，不能降级为定义、读坐标或历史题。quote 仍只能取自对应 ref 的课件 text。原题缺图或无法匹配就返回空数组。map4 使用 4-variable K-map (AB rows, CD columns)，表头和行按 00,01,11,10，原表按行或列循环平移一至三格，求最简 SOP。map3 必须让学生求全部乘积项或最简 SOP，题干包含 3-variable K-map (AB rows, C columns) 和 Markdown 表，所有格子明确写 0 或 1。只允许把原表的两列互换，或将原表的四行按格雷码循环平移一至三行，或两者组合。不得改变标签顺序。保持一组跨边四格和两组重叠两格时优先交换列。不要在题干透露圈法。
"""
    return generate(prompt + rules + json.dumps(templates,ensure_ascii=False))


def bind_prototypes(batch, raw, sources):
    seen = set()
    for q, record in zip(batch,raw):
        options = sources[record["ref"]]["prototypes"]
        i = record.get("prototype")
        if type(i) is not int or not 0 <= i < len(options):
            raise ValueError("缺少有效的例题下标 prototype。")
        t = options[i]
        stem = q["question"]
        if t["kind"] in ("map3","map4"):
            from exam_sop_local import BASE, GRAY, _grid, _map_question
            n=int(t["kind"][-1])
            cols=_grid(n)
            rows=[[v.strip().strip("*$ ") for v in line.strip().strip("|").split("|")]
                  for line in stem.splitlines() if line.count("|")>=2]
            if (len(rows)!=6 or tuple(rows[0][1:])!=cols or tuple(r[0] for r in rows[2:])!=GRAY
                or any(len(r)!=len(cols)+1 or any(v not in ("0","1") for v in r[1:]) for r in rows[2:])):
                raise ValueError("卡诺图行列或格值无效。")
            data=tuple("".join(r[1:]) for r in rows[2:])
            original=t.get("grid",BASE[n])
            variants={tuple(row[k:]+row[:k] for row in original[j:]+original[:j])
                      for j in range(4) for k in range(len(cols))}
            if data==original or data not in variants:
                raise ValueError("请按原型平移卡诺图，保留原题圈组难度。")
            # Use the checked table as input. Rebuild stem, answer and options together.
            off=tuple(sorted(int(row+col,2) for row,line in zip(GRAY,data)
                             for col,value in zip(cols,line) if value=="0"))
            q.update(_map_question(n,off,q["type"]))
            key = ("map",n,data)
        else:
            # Ignore typography, not mathematical signs. Keep negation and operand order.
            compact = re.sub(r"[\s$]+","",stem).casefold()
            key = ("text",compact)
            if compact==re.sub(r"[\s$]+","",_START.sub("",t["text"])).casefold():
                raise ValueError("题目照搬原型，请变更输入并重新求解。")
            sets = re.findall(r"(?:Σ|∑|Π|\\sum|\\prod)\s*[mM]?\s*[\(\{]([\d,\s]+)[\)\}]",stem)
            if sets:
                key = ("indices",t["file"],t["page"],
                       tuple(tuple(sorted(map(int,re.findall(r"\d+",group)))) for group in sets))
                original_sets = re.findall(r"(?:Σ|∑|Π|\\sum|\\prod)\s*[mM]?\s*[\(\{]([\d,\s]+)[\)\}]", t["text"])
                if original_sets and key[-1] == tuple(tuple(sorted(map(int,re.findall(r"\d+",g)))) for g in original_sets):
                    raise ValueError("最小项或最大项数据没有变化，请重新改编。")
        if key in seen:
            raise ValueError("本批出现重复题目或数据，请更换输入再出题。")
        seen.add(key)
        q["prototype_source"] = f"{t['file']} · P{t['page']}"
        q["explanation"] += "\n\n例题原型 · " + q["prototype_source"]


def _demo():
    """VS Code test: no Streamlit session, account files or AI calls."""
    import sys
    if sys.argv[1:]:
        for arg in sys.argv[1:]:
            path = Path(arg)
            if not path.is_file() or path.suffix.lower()!=".pdf":
                print("请选择有效 PDF 文件。")
                continue
            items = list(read_prototypes(path))
            print(f"{path.name} · {len(items)} 个候选例题")
            for item in items:
                print(f"P{item['page']}  {item['text'][:100]}")
        return
    from exam_sop_local import GRAY
    import random
    # Build the same table format expected from the model; use the actual validator.
    page = 1
    original = ("1100","0110","0011","1001")
    shift = random.randrange(1,4)
    rows = original[shift:]+original[:shift]
    table = ["|AB/CD|00|01|11|10|","|---|---|---|---|---|"]
    table.extend("|"+row+"|"+"|".join(line)+"|" for row,line in zip(GRAY,rows))
    q = dict(type="Calculation",question="\n".join(table))
    t = dict(kind="map4",file="demo.pdf",page=page,grid=original)
    bind_prototypes([q],[dict(ref=0,prototype=0)],{0:dict(prototypes=[t])})
    print("离线校验 · 自建示例 · 未调用 AI 或向量检索\n")
    print(q["question"])
    try:
        input("\n按 Enter 查看中英文解析。")
    except EOFError:
        pass
    print(q["explanation"])


if __name__=="__main__":
    _demo()
