"""Account-specific onboarding. Only the current step is stored, never credentials."""
from contextlib import closing
import streamlit as st
from subject_ui import database

STEPS = [
    ("欢迎使用 ExamMind", "从一份 PDF 开始，了解怎样整理课件、复习和组卷。浏览引导不会调用 AI。", ""),
    ("先去资料管理", "各科的课件、笔记和错题分开保存。下一步会打开「资料管理」。", "资料管理"),
    ("选择科目，上传课件", "在「当前科目」输入名称，按回车确认。选择 PDF 后自动保存。首次速记或问答会自动准备检索。", "upload"),
    ("复习课件", "直接阅读原页，或提取知识点后查看导图和速记。课件问答可以展开引用，回到原页核对。", "复习课件"),
    ("做练习或组卷", "「做练习」按例题练习。「组卷考试」可以自选题型、重做历年原卷，或按真卷生成模拟题。", "组卷考试"),
    ("回到错题本", "按来源复习错题，掌握后再标记。随时可从侧栏「使用帮助」重新查看引导。", "错题本"),
]


def save_step(step):
    with closing(database()) as db, db:
        db.execute("INSERT OR REPLACE INTO preference(slot,id) VALUES (2,?)", (str(step),))


def help_menu():
    with st.popover("使用帮助", icon=":material/help_outline:", width="stretch"):
        st.button("重新播放新手引导", on_click=save_step, args=(0,), width="stretch")
        st.markdown("""**上传课件**

在资料管理输入科目并按回车，上传文字版 PDF。扫描件可阅读，提取文字前请先做 OCR。

**复习与问答**

在资料管理点「准备知识点 → 提取知识点」，再去复习课件查看速记。课件问答可直接选文件提问。首次检索可能要下载模型。

**考试与错题**

自选题型需要可识别的课件例题。没有匹配时可换考点或重做历年原卷。提交后去错题本按来源查看。

**AI 设置**

在侧栏启用 DeepSeek。提取、问答和 AI 出题会发送相关内容并消耗额度。阅读原页和重做原卷无需密钥。

**准备失败怎么办？**

确认 PDF 可选中文字。若检索模型暂时不可用，速记会尝试使用知识点所在页。问答可稍后重试。""")


def show_guide():
    with closing(database()) as db:
        row = db.execute("SELECT id FROM preference WHERE slot=2").fetchone()
    step = int(row[0]) if row else 0
    if not 0 <= step < len(STEPS):
        return
    title, body, target = STEPS[step]
    event = _tour(data=dict(step=step, count=len(STEPS), title=title, body=body, target=target),
                  key=f"tour_{step}", on_action_change=lambda: None)
    action = getattr(event, "action", None)
    if action not in ("back", "next", "skip", "upload"):
        return
    dest = step - 1 if action == "back" else step + 1
    if action in ("skip", "upload") or dest == len(STEPS):
        dest = -1
    save_step(dest)
    if dest == 2 or action == "upload":
        from navigation import go
        go("资料管理", "课件管理")
    st.rerun()


_tour = st.components.v2.component("exammind_guide_v1", html="<span hidden></span>", js=r"""
export default function render({parentElement, data, setTriggerValue}) {
    const marker = parentElement.querySelector('span');
    if (!marker || marker.active) return;
    marker.active = true;
    // Never leave an orphan overlay after a Streamlit rerun or logout.
    const modal = document.createElement("dialog");
    modal.id = "em-tour";
    modal.innerHTML = `<style>
    #em-tour{position:fixed;inset:0;margin:0;padding:0;width:100vw;height:100dvh;max-width:none;max-height:none;
      border:0;background:transparent;overflow:hidden;color:#162e52;font:16px/1.6 system-ui,sans-serif}
    #em-tour::backdrop{background:transparent}
    #em-tour .spot{position:absolute;pointer-events:none;border-radius:14px;box-shadow:0 0 0 300vmax #07193488,0 0 0 3px #69caff}
    #em-tour article{box-sizing:border-box;position:absolute;width:min(360px,94vw);max-height:88dvh;overflow:auto;
      background:white;border-radius:18px;padding:22px;box-shadow:0 14px 50px #06214a33}
    #em-tour header,#em-tour footer{display:flex;align-items:center;justify-content:space-between;gap:8px}
    #em-tour header{font-weight:600;font-size:14px;color:#146fc3}
    #em-tour h2{font:700 23px/1.35 system-ui;margin:14px 0 8px;color:#142e53}
    #em-tour p{margin:0 0 20px;color:#415877;font-size:15px}
    #em-tour button{font:inherit;border:none;cursor:pointer;background:transparent;color:#23629d;padding:7px 4px}
    #em-tour .next{margin-left:auto;background:#1074ce;color:white;padding:10px 16px;border-radius:10px;font-weight:600}
    #em-tour button:focus-visible{outline:3px solid #8acafa;outline-offset:2px}
    #em-tour .arrow{position:absolute;width:16px;height:16px;transform:rotate(45deg);background:white}
    </style><div class="spot"></div><article><header><span></span><button data-act="skip">跳过</button></header>
    <h2 id="em-tour-title"></h2><p></p><footer><button data-act="back">← 上一步</button>
    <button class="next" data-act="next" autofocus></button></footer></article><div class="arrow"></div>`;
    modal.setAttribute("aria-labelledby","em-tour-title");
    const find = s => modal.querySelector(s), card=find("article"), spot=find(".spot"), arrow=find(".arrow");
    find("header span").textContent="ExamMind   ·   "+(data.step+1)+" / "+data.count;
    find("h2").textContent=data.title;
    find("p").textContent=data.body;
    find('[data-act=back]').hidden=!data.step;
    const next=find(".next");
    if(data.target && data.target!=="upload" && window.innerWidth<760)
        find("p").textContent="展开左上角侧栏，选择「"+data.target+"」。"+data.body;
    next.textContent=["开始体验 →","去资料管理 →","下一步 →","下一步 →","下一步 →","开始学习"][data.step];
    if(data.step===2){
        const upload=document.createElement("button");
        upload.dataset.act="upload";upload.textContent="现在上传";
        next.before(upload);
    }
    document.body.append(modal);
    modal.showModal();
    let last, observer;
    function position(){
        const W=modal.clientWidth,H=modal.clientHeight,w=card.offsetWidth,h=card.offsetHeight;
        let x=(W-w)/2,y=(H-h)/2;
        const small=W<760;
        const target=data.target==="upload"?document.querySelector(".st-key-guide_pdf"):
          [...document.querySelectorAll('[data-testid="stSidebar"] button')].find(b=>b.innerText.trim()===data.target && data.target);
        if(target && last!==target && target.getBoundingClientRect().left>=0){last=target;target.scrollIntoView({block:"nearest",behavior:"instant"})}
        const r=target?.getBoundingClientRect();
        arrow.hidden=true;
        spot.style.cssText="width:0;height:0;left:0;top:0";
        if(small)y=H-h-12;
        if(r && r.width && r.left>=0 && r.right<=W+1 && r.bottom<=H && r.top>=0){
            const side=!small && r.right+w+38<W;
            if(side || r.bottom+h+36<H || (!small && r.top>h+36)){
                spot.style.cssText="left:"+(r.left-4)+"px;top:"+(r.top-4)+"px;width:"+(r.width+8)+"px;height:"+(r.height+8)+"px";
                const mid=r.top+r.height/2;
                if(side){x=r.right+22;y=Math.max(12,Math.min(H-h-12,mid-h/2))}
                else if(!small){x=Math.min(W-w-12,Math.max(12,r.left));y=r.bottom+h+36<H?r.bottom+22:r.top-h-22}
                const ax=side?x:Math.max(x+22,Math.min(x+w-22,r.left+r.width/2));
                const ay=side?Math.max(y+22,Math.min(y+h-22,mid)):(y>=r.bottom?y:y+h);
                arrow.hidden=false;arrow.style.left=(ax-8)+"px";arrow.style.top=(ay-8)+"px";
            }
        }
        card.style.left=x+"px";card.style.top=y+"px";
    }
    const cleanup=()=>{observer.disconnect();window.removeEventListener("resize",position);modal.remove();marker.active=false};
    observer=new MutationObserver(()=>{if(!marker.isConnected)cleanup();else position()});
    observer.observe(document.body,{childList:true,subtree:true});
    window.addEventListener("resize",position);
    position();
    function send(action){cleanup();setTriggerValue("action",action)}
    modal.onclick=e=>{if(e.target.dataset.act)send(e.target.dataset.act)};
    modal.oncancel=e=>{e.preventDefault();send("skip")};
    return cleanup;
}
""")
