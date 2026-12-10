(() => {
  "use strict";

  const TOPICS = Array.isArray(window.FAQ_TOPICS) ? window.FAQ_TOPICS : [];
  const topicTabs = document.getElementById("topicTabs");
  const suggestionGrid = document.getElementById("suggestionGrid");
  const quickMini = document.getElementById("quickMini");
  const welcome = document.getElementById("welcome");
  const messages = document.getElementById("messages");
  const chatWindow = document.getElementById("chatWindow");
  const input = document.getElementById("questionInput");
  const form = document.getElementById("askForm");
  const sendBtn = document.getElementById("sendBtn");
  const candidatePanel = document.getElementById("candidatePanel");
  const confidenceCard = document.getElementById("confidenceCard");
  const clearChatBtn = document.getElementById("clearChatBtn");
  const newChatBtn = document.getElementById("newChatBtn");
  const toastEl = document.getElementById("toast");

  let activeTopic = TOPICS.length ? TOPICS[0].key : "";
  let isAsking = false;
  let generation = 0;
  let toastTimer = null;

  function escapeHtml(text) {
    return String(text == null ? "" : text).replace(/[&<>'"]/g, (ch) => ({
      "&": "&amp;",
      "<": "&lt;",
      ">": "&gt;",
      "'": "&#39;",
      '"': "&quot;"
    }[ch]));
  }

  function nowTime() {
    return new Date().toLocaleTimeString("zh-CN", {
      hour: "2-digit",
      minute: "2-digit",
      hour12: false
    });
  }

  function getTopic(key) {
    return TOPICS.find((item) => item.key === key) || TOPICS[0] || null;
  }

  function showToast(message) {
    if (!toastEl) return;
    toastEl.textContent = message;
    toastEl.classList.add("is-visible");
    window.clearTimeout(toastTimer);
    toastTimer = window.setTimeout(() => {
      toastEl.classList.remove("is-visible");
    }, 1800);
  }

  function scrollToBottom(force) {
    if (!chatWindow) return;
    const nearBottom = chatWindow.scrollHeight - chatWindow.scrollTop - chatWindow.clientHeight < 120;
    if (force || nearBottom) {
      window.requestAnimationFrame(() => {
        chatWindow.scrollTop = chatWindow.scrollHeight;
      });
    }
  }

  function autoResize() {
    if (!input) return;
    input.style.height = "auto";
    input.style.height = Math.min(input.scrollHeight, 132) + "px";
  }

  function renderSuggestions(key) {
    const topic = getTopic(key);
    if (!topic || !suggestionGrid) return;
    const questions = topic.questions.slice(0, 4);
    suggestionGrid.innerHTML = questions.map((question, index) => `
      <button class="suggestion-card" type="button" data-question="${escapeHtml(question)}">
        <span class="suggestion-icon">${escapeHtml(topic.icon)}</span>
        <span class="suggestion-copy">
          <strong>${escapeHtml(question)}</strong>
          <small>${escapeHtml(topic.title)} · 示例 ${String(index + 1).padStart(2, "0")}</small>
        </span>
        <span class="suggestion-arrow">→</span>
      </button>
    `).join("");
  }

  function setTopic(key, options) {
    const topic = getTopic(key);
    if (!topic) return;
    const opts = options || {};
    activeTopic = topic.key;
    if (topicTabs) {
      topicTabs.querySelectorAll(".topic-item").forEach((tab) => {
        const isActive = tab.dataset.topic === topic.key;
        tab.classList.toggle("active", isActive);
        tab.setAttribute("aria-pressed", isActive ? "true" : "false");
      });
    }
    renderSuggestions(topic.key);
    if (opts.notify) {
      showToast("已切换到「" + topic.title + "」，点击问题填入提问框");
    }
  }

  function selectQuestion(question) {
    if (!input) return;
    input.value = question;
    autoResize();
    input.focus();
    input.setSelectionRange(input.value.length, input.value.length);
    showToast("已填入提问框，点击发送即可提问");
  }

  function renderCandidates(items) {
    if (!items || !items.length) {
      return '<div class="candidate-empty"><strong>暂无候选</strong>没有找到可展示的候选问题</div>';
    }
    return items.map((item) => {
      const score = Number(item.score) || 0;
      const width = Math.max(0, Math.min(100, Math.round(score * 100)));
      return `
        <button class="candidate-card${item.rank === 1 ? " top" : ""}" type="button"
          data-question="${escapeHtml(item.question)}" title="点击填入提问框">
          <span class="candidate-topline">
            <span class="candidate-rank">${escapeHtml(item.rank)}</span>
            <span class="candidate-source">${escapeHtml(item.source)}</span>
            <span class="candidate-score">${score.toFixed(4)}</span>
          </span>
          <span class="candidate-question">${escapeHtml(item.question)}</span>
          <span class="candidate-track"><i style="width:${width}%"></i></span>
        </button>
      `;
    }).join("");
  }

  function renderInspectorEmpty() {
    if (confidenceCard) {
      confidenceCard.classList.add("is-empty");
      confidenceCard.innerHTML = `
        <div class="confidence-empty-icon">⌕</div>
        <strong>等待提问</strong>
        <p>提交问题后，这里展示最高相似度<br>与可解释的 Top-3 候选</p>
      `;
    }
    if (candidatePanel) {
      candidatePanel.innerHTML = `
        <div class="candidate-empty">
          <strong>Top-3 候选问题</strong>
          候选问题与匹配结果分开显示，<br>点击候选可填入提问框继续追问
        </div>
        <div class="inspector-flow">
          <div class="flow-head">LOCAL RETRIEVAL</div>
          <div class="flow-step">
            <span>01</span>
            <div><strong>问题表示</strong><small>字符 + IDF 加权向量</small></div>
          </div>
          <div class="flow-step">
            <span>02</span>
            <div><strong>相似度排序</strong><small>余弦相似度取 Top-3</small></div>
          </div>
          <div class="flow-step">
            <span>03</span>
            <div><strong>置信度判断</strong><small>低于 0.45 时提示换一种问法</small></div>
          </div>
        </div>
      `;
    }
  }

  function renderInspectorLoading() {
    if (confidenceCard) {
      confidenceCard.classList.remove("is-empty");
      confidenceCard.innerHTML = '<div class="candidate-skeleton" style="height:86px"></div>';
    }
    if (candidatePanel) {
      candidatePanel.innerHTML = `
        <div class="candidate-skeleton"></div>
        <div class="candidate-skeleton"></div>
        <div class="candidate-skeleton"></div>
      `;
    }
  }

  function renderInspector(data) {
    const score = Number(data.score) || 0;
    const width = Math.max(0, Math.min(100, Math.round(score * 100)));
    if (confidenceCard) {
      confidenceCard.classList.remove("is-empty");
      confidenceCard.innerHTML = `
        <div class="confidence-top">
          <div>
            <span>最佳匹配度</span>
            <div class="confidence-score">${escapeHtml(data.score_text)}</div>
            <span class="confidence-label ${escapeHtml(data.level)}">${escapeHtml(data.confidence)}</span>
          </div>
          <span class="top3-badge">MATCH</span>
        </div>
        <div class="confidence-meter"><div style="width:${width}%"></div></div>
        <div class="confidence-matched">
          <strong>最匹配问题</strong>
          ${escapeHtml(data.matched_question)}
        </div>
      `;
    }
    if (candidatePanel) {
      candidatePanel.innerHTML = renderCandidates(data.candidates);
    }
  }

  function userMessage(question) {
    return `
      <article class="message user">
        <div class="user-avatar">我</div>
        <div class="message-body">
          <div class="bubble user-bubble">${escapeHtml(question)}</div>
          <div class="message-meta"><span>${nowTime()}</span><span class="meta-dot"></span><span>已发送</span></div>
        </div>
      </article>
    `;
  }

  function loadingMessage() {
    return `
      <article class="message assistant loading-message">
        <div class="assistant-avatar">A</div>
        <div class="message-body">
          <div class="bubble assistant-bubble loading-bubble">
            <span class="typing-dots"><i></i><i></i><i></i></span>
            <span>正在检索本地 FAQ 知识库…</span>
          </div>
        </div>
      </article>
    `;
  }

  function typeAnswer(target, text, gen, index) {
    if (!target || gen !== generation) return;
    const cursor = index || 0;
    if (cursor === 0) {
      target.textContent = "";
      target.classList.remove("done");
    }
    if (cursor >= text.length) {
      target.classList.add("done");
      scrollToBottom(false);
      return;
    }
    target.textContent += text.charAt(cursor);
    if (cursor % 4 === 0) scrollToBottom(false);
    window.setTimeout(() => typeAnswer(target, text, gen, cursor + 1), 16);
  }

  function resultHtml(data) {
    const score = Number(data.score) || 0;
    const width = Math.max(0, Math.min(100, Math.round(score * 100)));
    const topSource = Array.isArray(data.candidates) && data.candidates[0]
      ? data.candidates[0].source
      : "本地 FAQ";
    return `
      <div class="answer-head">
        <span class="answer-label">匹配结果</span>
        <span class="confidence-pill ${escapeHtml(data.level)}">${escapeHtml(data.confidence)}</span>
      </div>
      <div class="matched-question">
        <span class="matched-question-text"><strong>最匹配问题</strong> · ${escapeHtml(data.matched_question)}</span>
        <span class="match-source">来源 · ${escapeHtml(topSource || "本地 FAQ")}</span>
      </div>
      <div class="answer-text typing-answer"></div>
      ${data.message ? `<div class="low-confidence-note">${escapeHtml(data.message)}</div>` : ""}
      <div class="score-block">
        <div class="score-line"><span>检索相似度</span><strong>${escapeHtml(data.score_text)}</strong></div>
        <div class="score-track"><div class="score-fill" style="width:${width}%"></div></div>
      </div>
      <div class="answer-actions">
        <button class="text-action" type="button" data-copy="1">复制回答</button>
      </div>
    `;
  }

  function errorMessage(text) {
    return `
      <article class="message assistant">
        <div class="assistant-avatar">A</div>
        <div class="message-body">
          <div class="bubble assistant-bubble">
            <div class="answer-head"><span class="answer-label">提示</span></div>
            <div class="answer-text">${escapeHtml(text)}</div>
          </div>
        </div>
      </article>
    `;
  }

  async function ask(question) {
    const q = String(question || "").trim();
    if (!q) {
      input.focus();
      showToast("请先输入一个问题");
      return;
    }
    if (isAsking) return;

    isAsking = true;
    sendBtn.disabled = true;
    const gen = ++generation;

    input.value = "";
    autoResize();
    welcome.classList.add("is-hidden");
    messages.insertAdjacentHTML("beforeend", userMessage(q));
    messages.insertAdjacentHTML("beforeend", loadingMessage());
    renderInspectorLoading();
    scrollToBottom(true);

    const loading = messages.querySelector(".loading-message:last-child");
    try {
      const res = await fetch("/api/ask?question=" + encodeURIComponent(q));
      if (!res.ok) throw new Error("HTTP " + res.status);
      const data = await res.json();
      if (gen !== generation) return;

      if (!data.ok) {
        if (loading) loading.outerHTML = errorMessage(data.message || "查询失败，请稍后再试。");
        renderInspectorEmpty();
        return;
      }

      if (loading) {
        loading.classList.remove("loading-message");
        const bubble = loading.querySelector(".assistant-bubble");
        bubble.classList.remove("loading-bubble");
        bubble.innerHTML = resultHtml(data);
        const target = bubble.querySelector(".typing-answer");
        typeAnswer(target, String(data.answer || ""), gen, 0);
      }
      renderInspector(data);
      scrollToBottom(true);
    } catch (error) {
      if (gen !== generation) return;
      if (loading) loading.outerHTML = errorMessage("查询失败：" + error.message + "，请确认本地服务仍在运行。");
      renderInspectorEmpty();
    } finally {
      if (gen === generation) {
        isAsking = false;
        sendBtn.disabled = false;
      }
    }
  }

  function clearChat(options) {
    const opts = options || {};
    generation += 1;
    isAsking = false;
    sendBtn.disabled = false;
    messages.innerHTML = "";
    welcome.classList.remove("is-hidden");
    chatWindow.scrollTop = 0;
    input.value = "";
    autoResize();
    renderInspectorEmpty();
    if (opts.focus !== false) input.focus();
    if (opts.notify !== false) showToast("已开始新对话");
  }

  async function copyText(text) {
    try {
      await navigator.clipboard.writeText(text);
      showToast("回答已复制");
    } catch (error) {
      const area = document.createElement("textarea");
      area.value = text;
      area.style.position = "fixed";
      area.style.opacity = "0";
      document.body.appendChild(area);
      area.select();
      document.execCommand("copy");
      area.remove();
      showToast("回答已复制");
    }
  }

  topicTabs.addEventListener("click", (event) => {
    const tab = event.target.closest(".topic-item");
    if (tab) setTopic(tab.dataset.topic, { notify: true });
  });

  suggestionGrid.addEventListener("click", (event) => {
    const card = event.target.closest("[data-question]");
    if (card) selectQuestion(card.dataset.question);
  });

  quickMini.addEventListener("click", (event) => {
    const item = event.target.closest("[data-question]");
    if (item) selectQuestion(item.dataset.question);
  });

  candidatePanel.addEventListener("click", (event) => {
    const card = event.target.closest("[data-question]");
    if (card) selectQuestion(card.dataset.question);
  });

  messages.addEventListener("click", (event) => {
    const copyBtn = event.target.closest("[data-copy]");
    if (!copyBtn) return;
    const text = copyBtn.closest(".assistant-bubble").querySelector(".answer-text").textContent;
    copyText(text);
  });

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    ask(input.value);
  });

  input.addEventListener("input", autoResize);
  input.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      ask(input.value);
    }
  });

  clearChatBtn.addEventListener("click", () => clearChat());
  newChatBtn.addEventListener("click", () => clearChat());

  setTopic(activeTopic, { notify: false });
  renderInspectorEmpty();
  autoResize();

  const initialQuestion = new URLSearchParams(window.location.search).get("q");
  if (initialQuestion) {
    input.value = initialQuestion;
    autoResize();
    window.setTimeout(() => ask(initialQuestion), 260);
  } else {
    input.focus();
  }
})();
