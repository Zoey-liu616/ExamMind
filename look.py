import streamlit as st

def theme():
    st.markdown("""<style>
    .stApp{background:white;color:#132852}
    .stApp [data-testid=stHeader]{background:transparent}
    .stMain .stMainBlockContainer{max-width:1100px;padding-top:3.3rem}
    [data-testid=stSidebar]{background:#f3f8ff;border-right:1px solid #dfebfa}
    [data-testid=stSidebar] .stButton button{min-height:44px;border-radius:13px}
    [data-testid=stSidebar] .stButton button p{font-weight:600}
    .stApp button[kind=primary],.stApp button[kind=primaryFormSubmit]{background:#1276cd;color:white;border:0;border-radius:13px;padding:.65rem 1.15rem}
    .stApp button[kind=primary]:hover,.stApp button[kind=primaryFormSubmit]:hover{background:#0a60b3}
    .stApp button:disabled{opacity:.56}
    .stApp [data-testid=stTextInputRootElement],.stApp [data-baseweb=select]>div,.stApp [data-testid=stNumberInputContainer]{border-radius:12px;background:#f3f7fe;min-height:44px}
    .stApp [data-testid=stMetric]{background:#eff7ff;border-radius:16px;padding:12px 18px}
    .emlogo{display:flex;align-items:center;gap:10px;font:850 26px/1 system-ui;letter-spacing:-1px;color:#122953;margin-bottom:10px}
    .stMainBlockContainer:has(.st-key-welcome){max-width:1320px;padding:3.7rem 6% 2rem}
    .st-key-welcome{margin:clamp(24px,13vh,165px) auto 0}
    .st-key-welcome [data-testid=stForm]{background:white;padding:0;border:0;box-shadow:none}
    .st-key-welcome [data-testid=stTextInputRootElement]{min-height:50px;border:1px solid #c3d8ee}
    .st-key-welcome [data-testid=stTextInputRootElement]:focus-within{border-color:#1375cd}
    .st-key-welcome label p{font-size:17px;font-weight:650}
    .st-key-welcome button[kind=primaryFormSubmit]{width:100%;min-height:52px;margin-top:10px}
    .st-key-welcome button[kind=primaryFormSubmit] p{font-size:19px;font-weight:700}
    .emhello{font-size:clamp(32px,3.6vw,54px);font-weight:850;letter-spacing:-1px;line-height:1.3}
    .empic{width:100%;display:block}
    .emhint{font-size:clamp(14px,1.45vw,21px);font-weight:650;letter-spacing:.06em;padding:8px 0 0 2%}
    @media(max-width:740px){
    .stMainBlockContainer:has(.st-key-welcome){padding:2.8rem 7% 1rem}
    .st-key-welcome{margin:0 auto;max-width:440px}
    .st-key-welcome [data-testid=stHorizontalBlock]{flex-direction:column;gap:1rem}
    .st-key-welcome [data-testid=stColumn]{width:100%;flex:1 1 auto}
    .empic{max-width:270px;margin:auto}.emhint{text-align:center;font-size:13px}
    .emhello{font-size:25px}.emlogo{font-size:21px;margin:0}
    }
    </style>""",unsafe_allow_html=True)

def brand():
    st.markdown('<div class="emlogo"><svg width="38" height="34" viewBox="0 0 42 36"><path fill="#138fed" d="M0 9L21 1 42 9 21 17Z M0 18L8 15 21 20 34 15 42 18 21 26Z M0 27L8 24 21 29 34 24 42 27 21 35Z"/></svg>ExamMind</div>',unsafe_allow_html=True)

def hero():
    letters="""<g transform="translate(27 8) skewX(-7)" fill-rule="evenodd">
    <path d="M0 0H110V32H42V44H104V74H42V88H110V120H0Z"/>
    <path d="M113 0H164L185 33 209 0H258L212 57 260 120H208L184 86 160 120H110L158 58Z"/>
    <path d="M240 120L292 0H348L399 120H350L343 100H294L286 120ZM305 70H333L319 33Z"/>
    <path d="M404 120V0H454L485 50 517 0H566V120H523V58L485 114 447 58V120Z"/>
    <path d="M0 258V138H50L81 188 113 138H162V258H119V196L81 252 43 196V258Z"/>
    <path d="M174 138H221V258H174Z M233 258V138H276L331 198V138H374V258H332L276 198V258Z"/>
    <path d="M386 138H458Q535 138 535 198T458 258H386ZM432 173V223H453Q487 223 487 198T453 173Z"/>
    </g>"""
    art="""<svg class="empic" role="img" aria-label="ExamMind" viewBox="0 0 680 314" xmlns="http://www.w3.org/2000/svg">
    <defs><linearGradient id="leaf" x2=".26" y2="1"><stop stop-color="#efffa2"/><stop offset="1" stop-color="#b4db48"/></linearGradient><linearGradient id="book" x2="0" y2="1"><stop stop-color="#63beff"/><stop offset="1" stop-color="#1982dd"/></linearGradient></defs>
    <g fill="#e9658d" transform="translate(0 4)">"""+letters+"""</g><g fill="#fa80a6">"""+letters+"""</g>
    <path fill="#ffc342" d="M618 98Q621 119 640 120Q621 123 618 143Q615 124 596 120Q616 117 618 98Z"/>
    <g transform="translate(492 139)"><ellipse cx="86" cy="160" rx="81" ry="7" fill="#e8edf7"/>
    <path fill="url(#leaf)" d="M44 51C44 -12 127 -12 128 51C186 45 189 127 130 126L43 126C-15 122 -9 45 44 51Z"/>
    <path d="M74 72l-1 14m26-14-1 14" stroke="#102959" stroke-width="10" stroke-linecap="round"/>
    <path fill="#fff" d="M31 89Q62 87 86 103Q107 88 141 89L139 122H32Z"/>
    <path fill="url(#book)" d="M25 93L86 108 146 93V141L86 155 25 140Z"/>
    <path stroke="#1763b6" stroke-width="3" d="M86 108V154"/>
    <g fill="url(#leaf)"><circle cx="26" cy="117" r="12"/><circle cx="145" cy="117" r="12"/><ellipse cx="53" cy="146" rx="16" ry="19"/><ellipse cx="119" cy="146" rx="16" ry="19"/></g></g></svg>"""
    st.markdown(art.replace("\n","")+'<div class="emhint">课件复习　·　模拟考试　·　错题重做</div>',unsafe_allow_html=True)
