from accounts_bc import data_dir
import re, hashlib, json, pymupdf
from pathlib import Path
from functools import lru_cache
from itertools import combinations, permutations, product
import random


GRAY = ("00", "01", "11", "10")
# The question engine uses an empty fallback when a prototype lacks a grid.
BASE = {3: (), 4: ()}


def course_info(kind, digest):
    from accounts import account_dir
    from streamlit.runtime.scriptrunner import get_script_run_ctx
    if get_script_run_ctx(suppress_warning=True) is None:
        return {}
    try:
        path = account_dir() / "course_materials.json"
        record = json.loads(path.read_text(encoding="utf-8"))[kind][digest]
        return record if isinstance(record, dict) else {}
    except (OSError, ValueError, KeyError, TypeError):
        return {}


def _grid(n):
    return (("0","1") if n == 3 else GRAY)


@lru_cache(None)
def _variants(n, original):
    zeros = [format(i, f"0{n}b") for i in original]
    result = set()
    for perm in permutations(range(n)):
        for mask in range(2**n):
            off = tuple(sorted(int("".join(z[i] for i in perm),2)^mask for z in zeros))
            result.add(off)
    result.discard(tuple(sorted(int(z,2) for z in zeros)))
    return tuple(sorted(result))


def _bits(i,n):
    return format(i, f"0{n}b")


def _matches(pattern, bits):
    return all(c=="-" or c==b for c,b in zip(pattern,bits))


@lru_cache(512)
def _solve(n,off):
    ones = set(range(2**n))-set(off)
    cubes = {}
    for seq in product("01-",repeat=n):
        p = "".join(seq)
        cells = {i for i in range(2**n) if _matches(p,_bits(i,n))}
        if cells <= ones:
            cubes[p] = cells
    primes = [p for p,s in cubes.items() if not any(s<t for t in cubes.values())]
    for size in range(1,len(primes)+1):
        covers = [g for g in combinations(primes,size) if set().union(*(cubes[x] for x in g))==ones]
        if covers:
            return min(covers,key=lambda g:sum(n-x.count("-") for x in g))
    raise ValueError("找不到合法的 SOP 覆盖。")


def _term(p):
    return "".join((r"\overline{"+name+"}" if b=="0" else name) for name,b in zip("ABCD",p) if b!="-") or "1"


def _expression(terms):
    return " + ".join(_term(t) for t in terms)


def _signature(terms,n):
    return tuple(int(any(_matches(t,_bits(i,n)) for t in terms)) for i in range(2**n))


def _map_question(n,off,kind):
    cols = _grid(n)
    axis = "C" if n==3 else "CD"
    values = tuple(int(i not in off) for i in range(2**n))
    table = [f"|AB/{axis}|"+"|".join(cols)+"|","|"+"---|"*(1+len(cols))]
    for a in GRAY:
        table.append("|"+a+"|"+"|".join(str(values[int(a+b,2)]) for b in cols)+"|")
    body = "\n".join(table)
    forms = {
        "Multiple Choice":"Which expression is a minimum SOP for this map?",
        "Fill in the Blank":"Complete the minimum SOP: F = ___.",
        "Short Answer":"Identify the groups of 1s and explain which variables cancel in each product term. Give a minimum SOP.",
        "Calculation":"Determine the product terms and write a minimum SOP expression. Show your groups."
    }
    stem = f"{n}-variable K-map (AB rows, {axis} columns)\n\n{body}\n\n{forms[kind]}"
    terms = _solve(n,off)
    if _signature(terms,n)!=values:
        raise ValueError("化简结果与题图不一致。")
    answer = _expression(terms)
    opts,reasons = [],{}
    if kind=="Multiple Choice":
        alternatives = {}
        for j,t in enumerate(terms):
            for k,b in enumerate(t):
                if b=="-":
                    continue
                wrong = t[:k]+str(1-int(b))+t[k+1:]
                option = terms[:j]+(wrong,)+terms[j+1:]
                sig = _signature(option,n)
                if sig!=values and len(set(option))==len(terms):
                    alternatives[sig] = _expression(option)
        if len(alternatives)<3:
            raise ValueError("无法生成三个有效干扰项")
        choices = random.sample(list(alternatives.items()),3)+[(values,answer)]
        random.shuffle(choices)
        for letter,(sig,expr) in zip("ABCD",choices):
            opts.append("$"+expr+"$")
            if sig==values:
                answer=letter
                reasons[letter]="全部输入均与题图一致，且乘积项和文字数已取最小。 All inputs match, with the fewest terms and then the fewest literals."
            else:
                idx=next(i for i in range(2**n) if sig[i]!=values[i])
                reasons[letter]=f"代入 {'ABCD'[:n]} = {_bits(idx,n)}，该式输出 {sig[idx]}，图中为 {values[idx]}。 For input {_bits(idx,n)}, this gives {sig[idx]} instead of {values[idx]}."
    if not opts:
        answer = "$"+answer+"$"
    from exammind_coach_v1 import groups
    steps=groups(n,off,terms,_matches,_bits,_term,_expression,_signature)
    explanation = "\n\n".join(f"中：{zh}  \nEN: {en}" for zh,en in steps[3:])
    return dict(question=stem,options=opts,answer=answer,reasons=reasons,explanation=explanation,type=kind,coach_steps=steps)


def local_items(pdf):
    if not pdf.is_file():
        return []
    with pdf.open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    maps = course_info("decks", digest).get("maps", {})
    items = []
    for n in (3, 4):
        entry = maps.get(str(n))
        if not entry:
            continue
        rows = entry["rows"]
        off = tuple(sorted(int(a+b, 2) for a,row in zip(GRAY, rows)
                           for b,v in zip(_grid(n), row) if v == "0"))
        items.append((n, off, pdf.name, entry["page"], "", entry["page"], entry["quote"]))
    return items


def matches(pdf):
    return bool(local_items(pdf))


def paper_items(path):
    pattern = re.compile(r"\b[FY]\s*\(\s*A\s*,\s*B\s*,\s*C\s*(,\s*D\s*)?\)\s*=\s*[Σ∑]\s*m\s*\(\s*(\d+(?:\s*,\s*\d+)+)\s*\)")
    with pymupdf.open(path) as doc:
        for page, obj in enumerate(doc,1):
            text=" ".join(obj.get_text().split())
            if re.search(r"don't care|don’t care|[Σ∑]\s*d|\bPOS\b|\+\s*d\s*\(",text,re.I):
                continue
            found=list(pattern.finditer(text))
            if len(found)!=1 or not re.search(r"\bSOP\b|sum[ -]of[ -]products",text,re.I):
                continue
            m=found[0]
            if re.match(r"\s*[+×·]",text[m.end():]):
                continue
            n=4 if m[1] else 3
            ones=[int(s) for s in m[2].split(",")]
            if len(ones)!=len(set(ones)) or max(ones)>=2**n or len(ones)==2**n:
                continue
            off=tuple(sorted(set(range(2**n))-set(ones)))
            terms=_solve(n,off)
            if len(terms)<2 or any(all(p[i]=="-" for p in terms) for i in range(n)):
                continue
            yield n,off,page,m[0]


def controls(st,folder,allow_ai=True):
    pdf=(data_dir() / "uploads")/(folder.name+".pdf")
    if not matches(pdf):
        return None
    mode=st.radio("出题来源",["课件例题变式","历年卷变式"],horizontal=True)
    if mode=="原有出题方式":
        return None
    if mode=="课件例题变式":
        size=st.radio("卡诺图变量数",["三、四变量混合","三变量","四变量"],horizontal=True)
        dims={"三、四变量混合":[3,4],"三变量":[3],"四变量":[4]}[size]
        st.caption("按课件例题改编，每题本地验算，无需 AI。")
        return [row for row in local_items(pdf) if row[0] in dims]
    paths=sorted((data_dir() / "past_papers").glob("*/questions.pdf"))
    if not paths:
        st.info("请先在历年试卷重做中导入试卷。")
        return []
    def title(path):
        try:
            return json.loads(path.with_name("paper.json").read_text(encoding="utf-8"))["title"]
        except (OSError,ValueError,KeyError):
            return path.parent.name[:8]
    paper=st.selectbox("参考试卷",paths,format_func=title)
    try:
        sources={row[0]: row[5:] for row in local_items(pdf)}
        choices=[(n,o,title(paper),p,s,*sources[n]) for n,o,p,s in paper_items(paper) if n in sources]
    except Exception as e:
        st.error(f"无法读取试卷，{e}")
        return []
    if not choices:
        st.warning("没有匹配到可验算的题。当前仅识别文字版三、四变量 SOP 最小项题，例如 F(A,B,C) = Σm(0,2,5,7)。不支持扫描图和无关项。")
        return []
    item=st.selectbox("选择原题",choices,format_func=lambda x:f"P{x[3]} · {x[4]}")
    st.caption("保留原题变量数和最小项给法，变换输入并重新求解。题型按你的设置改编。")
    return [item]


def build(items,config,pdf):
    plan=[k for k,v in config.items() for _ in range(v)]
    if not items or not 1<=len(plan)<=20:
        raise ValueError("请选择有效原题和 1–20 道题。")
    pools=[]
    for item in items:
        variants=list(_variants(item[0],item[1]))
        random.shuffle(variants)
        pools.append(variants)
    result=[]
    for i,kind in enumerate(plan):
        j=i%len(items)
        n,origin,title,page,quote,source_page,source_quote=items[j]
        if not pools[j]:
            raise ValueError(f"本题只有 {len(_variants(n,origin))} 道不同变式，请减少题量。")
        off=pools[j].pop()
        q=_map_question(n,off,kind)
        if quote:
            heading,table,task=q["question"].split("\n\n")
            names=",".join("ABCD"[:n])
            nums=", ".join(str(x) for x in range(2**n) if x not in off)
            q["question"]=f"{heading}\n\nGiven {quote[0]}({names}) = Σm({nums}), draw the map.\n\n"+task
            q["explanation"]="先把各最小项对应的格填 1，其余填 0。  \nEN: Put 1 in the listed cells and 0 elsewhere.\n\n"+table+"\n\n"+q["explanation"]
            if quote[0]=="Y":
                q["coach_steps"]=[[x.replace("F =","Y =") for x in pair] for pair in q["coach_steps"]]
                for field in ("question","explanation"):
                    q[field]=q[field].replace("F =","Y =")
        src=f"{title} · P{page}"
        q.update(id=i+1,source=pdf,page=source_page,topic=f"{n}-variable Karnaugh Map · Minimum SOP",difficulty="原题变式",prototype_source=src,quote=source_quote)
        if quote:
            q["prototype_quote"]=quote
            q["prototype_page"]=page
        q["explanation"]+=f"\n\n改编自 {src}，已核对全部 {2**n} 种输入。  \nAdapted from {src}. Checked all {2**n} inputs."
        result.append(q)
    return result
