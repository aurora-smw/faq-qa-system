from html import escape
from pathlib import Path
from typing import List
from urllib.parse import quote

from fastapi import FastAPI
from fastapi.responses import HTMLResponse, JSONResponse

from src.data_utils import expand_questions, load_faq
from src.retriever import FAQRetriever

BASE_DIR = Path(__file__).resolve().parent
DATA_PATH = BASE_DIR / "data" / "faq_knowledge_base.csv"

_df = load_faq(DATA_PATH)
_items = expand_questions(_df)
_retriever = FAQRetriever()
_retriever.build_index(_items)

TOPIC_GROUPS = [
    {
        "key": "study",
        "title": "教务学习",
        "desc": "成绩、选课、考试、学分",
        "icon": "📘",
        "questions": ["成绩在哪里看？", "选修课在哪里选？", "考试时间在哪里看？", "英文成绩单怎么开？", "成绩单在哪里打印？", "课程免修怎么申请？", "课程替代怎么申请？", "学分认定怎么办理？", "第二课堂学分怎么查？", "英文在读证明怎么开？"],
    },
    {
        "key": "life",
        "title": "校园生活",
        "desc": "宿舍、校园卡、学生证、校车",
        "icon": "🏫",
        "questions": ["宿舍坏了怎么报修？", "学生证丢了怎么补办？", "校园卡丢了怎么办？", "校车时间在哪里看？", "校园卡怎么充值？", "宿舍门禁时间是几点？", "手机号怎么换绑？", "教务系统账号被锁怎么办？", "教务系统密码怎么改？", "系统问题怎么反馈？"],
    },
    {
        "key": "aid",
        "title": "资助发展",
        "desc": "奖学金、助学金、勤工助学、综合测评",
        "icon": "🎓",
        "questions": ["怎么申请奖学金？", "助学贷款怎么办理？", "勤工助学怎么申请？", "贫困生认定怎么申请？", "助学金什么时候发？", "综合测评在哪里查？", "综合测评怎么复核？", "校园活动怎么报名？", "志愿服务时长怎么认定？", "毕业手续怎么办理？"],
    },
    {
        "key": "library",
        "title": "图书自习",
        "desc": "图书馆、自习室、空教室",
        "icon": "📚",
        "questions": ["自习室怎么预约？", "空教室在哪里查？", "座位预约能取消吗？", "借过哪些书怎么查？", "图书馆怎么进？", "图书馆座位怎么预约？", "图书馆借书什么时候还？", "图书逾期了怎么办？", "图书馆开放时间是几点？", "电子资源怎么访问？"],
    },
    {
        "key": "career",
        "title": "就业服务",
        "desc": "招聘、推荐表、三方协议、就业指导",
        "icon": "💼",
        "questions": ["就业推荐表怎么弄？", "三方协议怎么办理？", "校园招聘在哪里看？", "就业咨询怎么预约？", "就业指导怎么预约？", "实习信息在哪里看？", "简历指导怎么预约？", "就业协议丢了怎么办？", "毕业去向怎么填？", "档案去向在哪里查？"],
    },
    {
        "key": "health",
        "title": "心理医疗",
        "desc": "心理咨询、校医院、医保",
        "icon": "💚",
        "questions": ["心理咨询怎么预约？", "校医院怎么看病？", "医保怎么报销？", "心理咨询要钱吗？", "心理咨询在哪里？", "校医院挂号怎么挂？", "校医院开放时间？", "发烧了去哪里看？", "医保卡怎么绑定？", "体检结果在哪里查？"],
    },
]

EXAMPLE_QUESTIONS = [topic["questions"][0] for topic in TOPIC_GROUPS]

app = FastAPI(title="FAQ 智能问答系统")


def confidence_label(score: float) -> str:
    if score >= 0.75:
        return "高置信匹配"
    if score >= 0.45:
        return "可参考匹配"
    return "低置信提示"


def confidence_class(score: float) -> str:
    if score >= 0.75:
        return "good"
    if score >= 0.45:
        return "mid"
    return "low"


def ask_payload(question: str) -> dict:
    question = question.strip()
    if not question:
        return {"ok": False, "message": "请输入问题后再提交。"}

    results = _retriever.search(question, top_k=3)
    best = results[0]
    answer = best.answer if best.score >= 0.45 else "未找到足够匹配的问题，请尝试换一种问法。"
    return {
        "ok": True,
        "question": question,
        "answer": answer,
        "matched_question": best.matched_question,
        "score": round(best.score, 4),
        "score_text": f"{best.score:.4f}",
        "confidence": confidence_label(best.score),
        "level": confidence_class(best.score),
        "message": "" if best.score >= 0.45 else "当前匹配度较低，建议尝试更完整的问题描述。",
        "candidates": [
            {
                "rank": index,
                "question": item.matched_question,
                "score": round(item.score, 4),
                "source": "标准问题" if item.source == "standard" else "扩展问法",
                "level": confidence_class(item.score),
            }
            for index, item in enumerate(results, start=1)
        ],
    }


def render_topic_tabs() -> str:
    tabs = []
    for idx, topic in enumerate(TOPIC_GROUPS):
        active = " active" if idx == 0 else ""
        tabs.append(
            f'<button class="topic-tab{active}" data-topic="{escape(topic["key"])}">'
            f'<span>{escape(topic["icon"])}</span><strong>{escape(topic["title"])}</strong></button>'
        )
    return "".join(tabs)


def render_topic_panels() -> str:
    panels = []
    for idx, topic in enumerate(TOPIC_GROUPS):
        active = " active" if idx == 0 else ""
        chips = "".join(
            f'<button class="question-chip" data-question="{escape(question)}">{escape(question)}</button>'
            for question in topic["questions"]
        )
        panels.append(
            f"""
            <section class="topic-panel{active}" data-panel="{escape(topic['key'])}">
              <div class="panel-head">
                <div class="panel-icon">{escape(topic['icon'])}</div>
                <div>
                  <h3>{escape(topic['title'])}</h3>
                  <p>{escape(topic['desc'])}</p>
                </div>
              </div>
              <div class="question-chips">{chips}</div>
            </section>
            """
        )
    return "".join(panels)


def render_mobile_quick_questions() -> str:
    return "".join(
        f'<button class="quick-btn" data-question="{escape(question)}">{escape(question)}</button>'
        for question in EXAMPLE_QUESTIONS
    )


def render_page() -> str:
    topic_tabs = render_topic_tabs()
    topic_panels = render_topic_panels()
    quick_questions = render_mobile_quick_questions()
    initial_question = quote(EXAMPLE_QUESTIONS[0])

    return f"""
    <!doctype html>
    <html lang="zh-CN">
      <head>
        <meta charset="utf-8" />
        <meta name="viewport" content="width=device-width, initial-scale=1" />
        <title>FAQ 智能问答系统</title>
        <style>
          :root {{
            --bg: #eef5ff;
            --panel: rgba(255,255,255,.82);
            --card: #ffffff;
            --text: #111827;
            --muted: #64748b;
            --primary: #2563eb;
            --primary2: #06b6d4;
            --border: #dbeafe;
            --green: #16a34a;
            --orange: #f97316;
            --red: #ef4444;
            --shadow: 0 24px 70px rgba(37,99,235,.14);
          }}
          * {{ box-sizing:border-box; }}
          body {{
            margin:0;
            min-height:100vh;
            font-family:"Microsoft YaHei","PingFang SC",Arial,sans-serif;
            color:var(--text);
            background:
              radial-gradient(circle at 8% 8%, rgba(37,99,235,.22), transparent 28%),
              radial-gradient(circle at 88% 12%, rgba(6,182,212,.18), transparent 30%),
              linear-gradient(180deg,#eff6ff 0%,#f8fafc 62%,#fff 100%);
          }}
          button,input {{ font-family:inherit; }}
          .app-shell {{ max-width:1220px; margin:0 auto; padding:22px; }}
          .app-topbar {{ display:flex; justify-content:space-between; align-items:center; gap:16px; margin-bottom:18px; }}
          .brand {{ display:flex; align-items:center; gap:12px; font-weight:900; }}
          .logo {{ width:44px; height:44px; border-radius:16px; display:grid; place-items:center; color:#fff; background:linear-gradient(135deg,var(--primary),var(--primary2)); box-shadow:0 14px 32px rgba(37,99,235,.26); }}
          .top-actions {{ display:flex; gap:10px; color:var(--muted); font-size:13px; }}
          .top-actions span {{ padding:8px 12px; border:1px solid var(--border); border-radius:999px; background:rgba(255,255,255,.72); }}
          .app-layout {{ display:grid; grid-template-columns:330px 1fr; gap:20px; align-items:start; }}
          .sidebar,.chat-area {{ background:var(--panel); border:1px solid rgba(191,219,254,.9); border-radius:30px; box-shadow:var(--shadow); backdrop-filter:blur(16px); }}
          .sidebar {{ padding:20px; position:sticky; top:18px; }}
          .side-title {{ margin:0 0 8px; font-size:22px; }}
          .side-desc {{ margin:0 0 16px; color:var(--muted); line-height:1.7; font-size:14px; }}
          .stats {{ display:grid; grid-template-columns:1fr 1fr; gap:10px; margin-bottom:18px; }}
          .stat {{ background:#fff; border:1px solid var(--border); border-radius:18px; padding:14px; }}
          .stat strong {{ display:block; color:#1d4ed8; font-size:24px; }}
          .stat span {{ color:var(--muted); font-size:12px; }}
          .topic-tabs {{ display:grid; gap:10px; }}
          .topic-tab {{ width:100%; border:1px solid var(--border); background:#fff; border-radius:18px; padding:12px; display:flex; align-items:center; gap:10px; cursor:pointer; text-align:left; color:var(--text); transition:.18s ease; }}
          .topic-tab span {{ width:34px; height:34px; border-radius:12px; background:#eff6ff; display:grid; place-items:center; }}
          .topic-tab.active,.topic-tab:hover {{ border-color:#93c5fd; transform:translateY(-1px); box-shadow:0 12px 26px rgba(37,99,235,.10); }}
          .chat-area {{ min-height:720px; overflow:hidden; }}
          .hero {{ padding:30px 30px 22px; border-bottom:1px solid var(--border); background:linear-gradient(135deg,rgba(255,255,255,.9),rgba(239,246,255,.72)); }}
          .eyebrow {{ display:inline-flex; padding:7px 11px; border-radius:999px; color:#1d4ed8; background:#dbeafe; font-size:13px; font-weight:800; }}
          h1 {{ margin:14px 0 10px; font-size:36px; line-height:1.15; letter-spacing:-.035em; }}
          .hero p {{ margin:0; color:var(--muted); line-height:1.8; }}
          .search-card {{ margin-top:20px; padding:10px; border:1px solid #bfdbfe; border-radius:22px; background:#fff; display:flex; gap:10px; }}
          .search-card input {{ flex:1; min-width:0; border:none; outline:none; padding:14px 12px; font-size:16px; }}
          .search-card button {{ border:none; border-radius:16px; color:#fff; font-weight:900; padding:0 22px; cursor:pointer; background:linear-gradient(135deg,var(--primary),#1d4ed8); box-shadow:0 12px 26px rgba(37,99,235,.22); }}
          .content-grid {{ display:grid; grid-template-columns:1fr 1fr; gap:18px; padding:20px; }}
          .panel-card {{ background:#fff; border:1px solid var(--border); border-radius:24px; padding:20px; box-shadow:0 16px 38px rgba(15,23,42,.05); }}
          .panel-card h2 {{ margin:0 0 14px; font-size:21px; }}
          .panel-title-row {{ display:flex; justify-content:space-between; align-items:center; gap:12px; margin-bottom:14px; }}
          .panel-title-row h2 {{ margin:0; }}
          .clear-chat-btn {{ border:1px solid #fecaca; background:#fff1f2; color:#be123c; border-radius:999px; padding:7px 11px; font-size:13px; font-weight:800; cursor:pointer; transition:.18s ease; }}
          .clear-chat-btn:hover {{ background:#ffe4e6; transform:translateY(-1px); }}
          .typing-answer::after {{ content:'▌'; color:#2563eb; animation:blink 1s steps(2,start) infinite; }}
          .typing-answer.done::after {{ content:''; }}
          @keyframes blink {{ 0%,45% {{ opacity:1; }} 46%,100% {{ opacity:0; }} }}
          .topic-panel {{ display:none; }}
          .topic-panel.active {{ display:block; }}
          .panel-head {{ display:flex; gap:12px; align-items:center; margin-bottom:16px; }}
          .panel-icon {{ width:52px; height:52px; border-radius:18px; display:grid; place-items:center; background:#eff6ff; font-size:25px; }}
          .panel-head h3 {{ margin:0 0 4px; }}
          .panel-head p {{ margin:0; color:var(--muted); font-size:14px; }}
          .question-chips,.quick-list {{ display:flex; flex-wrap:wrap; gap:10px; }}
          .question-chip,.quick-btn {{ border:1px solid #bfdbfe; background:#eff6ff; color:#1d4ed8; border-radius:999px; padding:10px 13px; cursor:pointer; transition:.18s ease; }}
          .question-chip:hover,.quick-btn:hover {{ background:#dbeafe; transform:translateY(-1px); }}
          .chat-window {{ display:flex; flex-direction:column; gap:14px; min-height:330px; }}
          .bubble {{ max-width:92%; padding:15px 17px; border-radius:20px; line-height:1.8; }}
          .bubble.user {{ align-self:flex-end; color:#fff; background:linear-gradient(135deg,var(--primary),var(--primary2)); border-bottom-right-radius:6px; }}
          .bubble.bot {{ align-self:flex-start; background:#f8fafc; border:1px solid #e2e8f0; border-bottom-left-radius:6px; }}
          .bot-title {{ font-weight:900; color:#1d4ed8; margin-bottom:8px; }}
          .meta-row {{ display:flex; flex-wrap:wrap; gap:8px; margin:10px 0; }}
          .pill {{ display:inline-flex; padding:6px 10px; border-radius:999px; font-size:12px; font-weight:800; }}
          .pill.good,.candidate-score.good {{ color:#15803d; background:#dcfce7; }}
          .pill.mid,.candidate-score.mid {{ color:#c2410c; background:#ffedd5; }}
          .pill.low,.candidate-score.low {{ color:#b91c1c; background:#fee2e2; }}
          .score-bar {{ height:9px; border-radius:999px; background:#e2e8f0; overflow:hidden; margin:10px 0 12px; }}
          .score-bar div {{ height:100%; background:linear-gradient(90deg,var(--primary),var(--primary2)); }}
          .answer {{ background:#ecfdf5; border:1px solid #bbf7d0; border-radius:16px; padding:13px; }}
          .candidate-list {{ display:grid; gap:10px; }}
          .candidate-row {{ display:grid; grid-template-columns:34px 1fr auto; align-items:center; gap:10px; padding:12px; border:1px solid #e2e8f0; border-radius:16px; background:#fff; }}
          .rank {{ width:30px; height:30px; display:grid; place-items:center; border-radius:10px; background:#dbeafe; color:#1d4ed8; font-weight:900; }}
          .candidate-main strong {{ display:block; margin-bottom:3px; }}
          .candidate-main span {{ color:var(--muted); font-size:12px; }}
          .candidate-score {{ padding:7px 9px; border-radius:999px; font-size:12px; font-weight:900; }}
          .quick-section {{ padding:0 20px 22px; }}
          .quick-section .panel-card {{ min-height:0; }}
          .loading {{ color:var(--muted); }}
          /* permanent-layout-optimization */
          body {{ background:linear-gradient(135deg,#eef6ff 0%,#f8fbff 45%,#ffffff 100%) !important; }}
          .app-shell {{ max-width:1380px !important; padding:18px !important; }}
          .app-topbar {{ position:sticky; top:0; z-index:20; padding:12px 14px; border:1px solid #dbeafe; border-radius:22px; background:rgba(255,255,255,.86); backdrop-filter:blur(16px); box-shadow:0 16px 38px rgba(37,99,235,.10); }}
          .app-layout {{ grid-template-columns:300px minmax(0,1fr) !important; gap:18px !important; }}
          .sidebar,.chat-area {{ border-radius:26px !important; }}
          .sidebar {{ padding:18px !important; max-height:calc(100vh - 105px); overflow:auto; }}
          .topic-tab {{ border-radius:16px !important; padding:13px 14px !important; }}
          .topic-tab strong {{ font-size:15px; }}
          .chat-area {{ min-height:calc(100vh - 105px) !important; }}
          .hero {{ padding:24px 26px 18px !important; }}
          .hero h1 {{ font-size:32px !important; margin:10px 0 8px !important; }}
          .search-card {{ margin-top:16px !important; border-radius:18px !important; box-shadow:0 14px 36px rgba(37,99,235,.10); }}
          .content-grid {{ grid-template-columns:minmax(360px,.9fr) minmax(420px,1.1fr) !important; gap:16px !important; padding:16px !important; }}
          .panel-card {{ border-radius:20px !important; padding:18px !important; }}
          .question-chips,.quick-list {{ gap:8px !important; }}
          .question-chip,.quick-btn {{ padding:9px 12px !important; background:#f8fbff !important; }}
          .chat-window {{ min-height:410px !important; max-height:560px; overflow:auto; padding-right:4px; }}
          .chat-window.empty-chat {{ min-height:0 !important; }}
          .bubble {{ max-width:96% !important; }}
          .candidate-row {{ grid-template-columns:30px 1fr auto !important; padding:10px !important; }}
          .candidate-section {{ padding:0 16px 18px !important; }}
          .standalone-candidates {{ border-color:#bfdbfe !important; background:linear-gradient(180deg,#ffffff,#f8fbff); }}
          .candidate-head {{ display:flex; justify-content:space-between; gap:14px; align-items:flex-start; margin-bottom:14px; }}
          .candidate-head h2 {{ margin:0 0 6px; }}
          .candidate-head p {{ margin:0; color:var(--muted); font-size:14px; line-height:1.6; }}
          .candidate-badge {{ flex:0 0 auto; color:#1d4ed8; background:#dbeafe; border-radius:999px; padding:7px 10px; font-size:12px; font-weight:900; }}
          .candidate-placeholder {{ min-height:0; padding:0; }}
          .quick-section {{ padding:0 16px 18px !important; }}
          .quick-section .panel-card {{ background:linear-gradient(180deg,#fff,#f8fbff); }}
          @media (max-width:980px) {{
            .app-layout {{ grid-template-columns:1fr; }}
            .sidebar {{ position:static; }}
            .content-grid {{ grid-template-columns:1fr; }}
          }}
          @media (max-width:620px) {{
            .app-shell {{ padding:12px; }}
            .top-actions {{ display:none; }}
            h1 {{ font-size:29px; }}
            .search-card {{ flex-direction:column; }}
            .search-card button {{ padding:13px; }}
            .chat-area {{ min-height:auto; }}
          }}
        </style>
      </head>
      <body>
        <div class="app-shell">
          <header class="app-topbar">
            <div class="brand"><div class="logo">FAQ</div><span>校园智能问答 App</span></div>
            <div class="top-actions"><span>80条FAQ</span><span>316个检索样本</span><span>Top-3可解释</span></div>
          </header>

          <main class="app-layout">
            <aside class="sidebar">
              <h2 class="side-title">主题分类</h2>
              <p class="side-desc">像正常 App 一样，先选主题，再点常见问题，也可以直接搜索。</p>
              <div class="stats">
                <div class="stat"><strong>80</strong><span>标准FAQ</span></div>
                <div class="stat"><strong>316</strong><span>检索样本</span></div>
                <div class="stat"><strong>236</strong><span>别名问法</span></div>
                <div class="stat"><strong>Top-3</strong><span>候选解释</span></div>
              </div>
              <div class="topic-tabs">{topic_tabs}</div>
            </aside>

            <section class="chat-area">
              <div class="hero">
                <span class="eyebrow">⚡ FastAPI 轻量版 Demo</span>
                <h1>校园 FAQ，一屏完成搜索与问答。</h1>
                <p>左侧切换主题，右侧查看问题与答案；搜索、候选解释和置信度集中展示。</p>
                <form id="askForm" class="search-card">
                  <input id="questionInput" value="" placeholder="例如：成绩在哪里看？" autocomplete="off" />
                  <button type="submit">提问</button>
                </form>
              </div>

              <div class="content-grid">
                <section class="panel-card">
                  <h2>当前主题</h2>
                  {topic_panels}
                </section>

                <section class="panel-card">
                  <div class="panel-title-row">
                    <h2>问答对话</h2>
                    <button id="clearChatBtn" class="clear-chat-btn" type="button">一键清除</button>
                  </div>
                  <div id="chatWindow" class="chat-window empty-chat"></div>
                </section>
              </div>

              <div class="candidate-section">
                <section class="panel-card standalone-candidates">
                  <div class="candidate-head">
                    <div>
                      <h2>Top-3 候选问题</h2>
                      <p>候选问题单独展示，便于解释系统为什么返回当前答案。</p>
                    </div>
                    <span class="candidate-badge">可解释检索</span>
                  </div>
                  <div id="candidatePanel" class="candidate-list candidate-placeholder"></div>
                </section>
              </div>

              <div class="quick-section">
                <section class="panel-card">
                  <h2>热门问题</h2>
                  <div class="quick-list">{quick_questions}</div>
                </section>
              </div>
            </section>
          </main>
        </div>

        <script>
          const tabs = Array.from(document.querySelectorAll('.topic-tab'));
          const panels = Array.from(document.querySelectorAll('.topic-panel'));
          const input = document.getElementById('questionInput');
          const form = document.getElementById('askForm');
          const chatWindow = document.getElementById('chatWindow');
          const candidatePanel = document.getElementById('candidatePanel');
          const clearChatBtn = document.getElementById('clearChatBtn');

          function setTopic(key) {{
            tabs.forEach(tab => tab.classList.toggle('active', tab.dataset.topic === key));
            panels.forEach(panel => panel.classList.toggle('active', panel.dataset.panel === key));
          }}

          function escapeHtml(text) {{
            return String(text).replace(/[&<>'"]/g, c => ({{'&':'&amp;','<':'&lt;','>':'&gt;',"'":'&#39;','"':'&quot;'}}[c]));
          }}

          function renderCandidates(items) {{
            return items.map(item => `
              <div class="candidate-row">
                <div class="rank">${{item.rank}}</div>
                <div class="candidate-main"><strong>${{escapeHtml(item.question)}}</strong><span>${{escapeHtml(item.source)}}</span></div>
                <div class="candidate-score ${{item.level}}">${{item.score.toFixed(4)}}</div>
              </div>
            `).join('');
          }}

          function scrollChatToBottom() {{
            chatWindow.scrollTop = chatWindow.scrollHeight;
          }}

          function typeAnswer(target, text, index = 0) {{
            if (index === 0) {{
              target.textContent = '';
              target.classList.remove('done');
            }}
            if (index >= text.length) {{
              target.classList.add('done');
              return;
            }}
            target.textContent += text[index];
            scrollChatToBottom();
            setTimeout(() => typeAnswer(target, text, index + 1), 22);
          }}

          async function ask(question) {{
            const q = question.trim();
            if (!q) return;
            input.value = q;
            chatWindow.classList.remove('empty-chat');
            chatWindow.insertAdjacentHTML('beforeend', `
              <div class="bubble user">${{escapeHtml(q)}}</div>
              <div class="bubble bot loading">正在检索 FAQ 知识库...</div>
            `);
            scrollChatToBottom();
            candidatePanel.classList.add('candidate-placeholder');
            candidatePanel.innerHTML = '正在生成 Top-3 候选问题...';
            const loadingBubble = chatWindow.querySelector('.bubble.loading:last-child');
            const res = await fetch('/api/ask?question=' + encodeURIComponent(q));
            const data = await res.json();
            if (!data.ok) {{
              if (loadingBubble) {{
                loadingBubble.classList.remove('loading');
                loadingBubble.innerHTML = escapeHtml(data.message || '查询失败');
              }}
              candidatePanel.classList.add('candidate-placeholder');
              candidatePanel.innerHTML = '暂无候选问题。';
              return;
            }}
            const width = Math.max(0, Math.min(100, Math.round(data.score * 100)));
            const resultHtml = `
              <div class="bot-title">匹配结果</div>
              <div class="meta-row">
                <span class="pill ${{data.level}}">${{escapeHtml(data.confidence)}}</span>
                <span class="pill mid">相似度：${{escapeHtml(data.score_text)}}</span>
              </div>
              <div><strong>最匹配问题：</strong>${{escapeHtml(data.matched_question)}}</div>
              <div class="score-bar"><div style="width:${{width}}%"></div></div>
              <div class="answer"><strong>标准答案：</strong><br><span class="typing-answer"></span></div>
              ${{data.message ? `<p>${{escapeHtml(data.message)}}</p>` : ''}}
            `;
            if (loadingBubble) {{
              loadingBubble.classList.remove('loading');
              loadingBubble.innerHTML = resultHtml;
            }}
            const answerTarget = loadingBubble ? loadingBubble.querySelector('.typing-answer') : null;
            if (answerTarget) {{
              typeAnswer(answerTarget, data.answer);
            }}
            candidatePanel.classList.remove('candidate-placeholder');
            candidatePanel.innerHTML = renderCandidates(data.candidates);
            scrollChatToBottom();
          }}

          function selectQuestion(question) {{
            input.value = question;
            input.focus();
          }}

          function clearChat() {{
            chatWindow.classList.add('empty-chat');
            chatWindow.innerHTML = '';
            candidatePanel.classList.add('candidate-placeholder');
            candidatePanel.innerHTML = '';
          }}

          tabs.forEach(tab => tab.addEventListener('click', () => setTopic(tab.dataset.topic)));
          document.querySelectorAll('[data-question]').forEach(btn => btn.addEventListener('click', () => selectQuestion(btn.dataset.question)));
          form.addEventListener('submit', event => {{ event.preventDefault(); ask(input.value); }});
          clearChatBtn.addEventListener('click', clearChat);
          // 初始状态保持空白；点击快捷问题只填入提问框，点击“提问”后慢速生成回答；连续提问会保留历史对话。
        </script>
      </body>
    </html>
    """


@app.get("/", response_class=HTMLResponse)
def home() -> str:
    return render_page()


@app.get("/topics", response_class=HTMLResponse)
def topics() -> str:
    return render_page()


@app.get("/ask", response_class=HTMLResponse)
def ask(question: str = "") -> HTMLResponse:
    safe_question = escape(question)
    return HTMLResponse(
        f"""
        <html><head><meta charset="utf-8"><meta http-equiv="refresh" content="0; url=/?q={quote(question)}"></head>
        <body><p>正在打开 App 式问答页面：{safe_question}</p></body></html>
        """
    )


@app.get("/api/ask")
def api_ask(question: str = "") -> JSONResponse:
    return JSONResponse(ask_payload(question))


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=7860)
