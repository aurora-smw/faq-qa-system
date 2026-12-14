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
  const stopBtn = document.getElementById("stopBtn");
  const candidatePanel = document.getElementById("candidatePanel");
  const confidenceCard = document.getElementById("confidenceCard");
  const clearChatBtn = document.getElementById("clearChatBtn");
  const topicPopup = document.getElementById("topicPopup");
  const topicPopupList = document.getElementById("topicPopupList");
  const topicPopupTitle = document.getElementById("topicPopupTitle");
  const topicPopupDesc = document.getElementById("topicPopupDesc");
  const topicPopupIcon = document.getElementById("topicPopupIcon");
  let popupReturnFocus = null;
  const newChatBtn = document.getElementById("newChatBtn");
  const toastEl = document.getElementById("toast");
  const aiBtn = document.getElementById("aiBtn");
  const mlBtn = document.getElementById("mlBtn");
  const metricsBody = document.getElementById("evalBody");
  const kbSearch = document.getElementById("kbSearch");
  const kbChips = document.getElementById("kbChips");
  const kbCount = document.getElementById("kbCount");
  const kbList = document.getElementById("kbList");
  const fbSummary = document.getElementById("fbSummary");
  const fbRecent = document.getElementById("fbRecent");
  const fbRefresh = document.getElementById("fbRefresh");
  const MIN_THINKING_MS = 620;
  const VIEW_NAMES = ["ask", "kb", "eval", "fb", "about", "train-data", "train-config", "train-train", "train-models", "train-predict"];

  let activeTopic = TOPICS.length ? TOPICS[0].key : "";
  let isAsking = false;
  let generation = 0;
  let toastTimer = null;
  let metricsLoaded = false;
  let aiAvailable = false;
  let aiEnabled = false;
  let mlAvailable = false;
  let mlEnabled = false;
  let mlAlpha = 0.6;
  let metricsRequest = null;
  let kbLoaded = false;
  let kbRequest = null;
  let kbData = null;
  let kbTopic = "all";
  let kbQuery = "";
  let currentView = "ask";
  let conversationHistory = [];
  let currentController = null;
  let currentStreamTarget = null;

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

  function pct(value) {
    return (Number(value || 0) * 100).toFixed(1);
  }

  function shortMethod(name) {
    return String(name || "")
      .replace("字符计数 + 余弦", "字符计数")
      .replace("字符 + IDF（当前）", "字符+IDF")
      .replace("字符 + 双字 IDF", "双字 IDF")
      .replace("字符 + BM25", "BM25");
  }

  function lineChart(methods) {
    const width = 640;
    const height = 258;
    const pad = { left: 52, right: 22, top: 24, bottom: 36 };
    const innerW = width - pad.left - pad.right;
    const innerH = height - pad.top - pad.bottom;
    const yMin = 0;
    const yMax = 100;
    const x = (index) => pad.left + (methods.length > 1 ? index * innerW / (methods.length - 1) : innerW / 2);
    const y = (value) => pad.top + (1 - (Number(value) * 100 - yMin) / (yMax - yMin)) * innerH;
    const grid = [0, 20, 40, 60, 80, 100].map((tick) => {
      const ty = y(tick / 100);
      return `<line class="chart-grid-line" x1="${pad.left}" y1="${ty}" x2="${width - pad.right}" y2="${ty}"></line>
        <text class="chart-tick" x="${pad.left - 8}" y="${ty + 3}" text-anchor="end">${tick}%</text>`;
    }).join("");
    const top1Points = methods.map((item, index) => `${x(index)},${y(item.top1)}`).join(" ");
    const top3Points = methods.map((item, index) => `${x(index)},${y(item.top3)}`).join(" ");
    const dots = methods.map((item, index) => {
      const x1 = x(index);
      const anchor = index === 0 ? "start" : "middle";
      const labelX = index === 0 ? x1 + 6 : x1;
      const top1Y = y(item.top1);
      const top3Y = y(item.top3);
      const top1LabelY = top1Y < pad.top + 16 ? top1Y + 17 : top1Y - 9;
      const top3LabelY = top3Y < pad.top + 16 ? top3Y + 17 : top3Y - 9;
      return `<circle cx="${x1}" cy="${top1Y}" r="4" fill="#6d5bd0" stroke="#fff" stroke-width="2"></circle>
        <circle cx="${x1}" cy="${top3Y}" r="4" fill="#18a77a" stroke="#fff" stroke-width="2"></circle>
        <text class="chart-value" x="${labelX}" y="${top1LabelY}" text-anchor="${anchor}">${pct(item.top1)}</text>
        <text class="chart-value alt" x="${labelX}" y="${top3LabelY}" text-anchor="${anchor}">${pct(item.top3)}</text>`;
    }).join("");
    const labels = methods.map((item, index) => `<text class="chart-method" x="${x(index)}" y="${height - 12}" text-anchor="middle">${escapeHtml(shortMethod(item.name))}</text>`).join("");
    return `<svg class="chart-svg" viewBox="0 0 ${width} ${height}" role="img" aria-label="不同检索方案的 Top-1 与 Top-3 对比曲线">
      ${grid}
      <line class="chart-axis-line" x1="${pad.left}" y1="${height - pad.bottom}" x2="${width - pad.right}" y2="${height - pad.bottom}"></line>
      <polyline points="${top3Points}" fill="none" stroke="#18a77a" stroke-width="2.2" stroke-linejoin="round" stroke-linecap="round"></polyline>
      <polyline points="${top1Points}" fill="none" stroke="#6d5bd0" stroke-width="2.6" stroke-linejoin="round" stroke-linecap="round"></polyline>
      ${dots}
      ${labels}
    </svg>`;
  }

  function groupedBars(standard, alias) {
    const width = 640;
    const height = 230;
    const pad = { left: 36, right: 22, top: 22, bottom: 42 };
    const innerW = width - pad.left - pad.right;
    const innerH = height - pad.top - pad.bottom;
    const groups = [
      ["Top-1", "top1"],
      ["Top-3", "top3"],
      ["MRR", "mrr"]
    ];
    const y = (value) => pad.top + (1 - Number(value || 0)) * innerH;
    const groupWidth = innerW / groups.length;
    const barWidth = Math.min(30, groupWidth * 0.25);
    const grid = [0, 25, 50, 75, 100].map((tick) => {
      const ty = y(tick / 100);
      return `<line class="chart-grid-line" x1="${pad.left}" y1="${ty}" x2="${width - pad.right}" y2="${ty}"></line>
        <text class="chart-tick" x="${pad.left - 8}" y="${ty + 3}" text-anchor="end">${tick}%</text>`;
    }).join("");
    const bars = groups.map(([label, key], index) => {
      const center = pad.left + groupWidth * index + groupWidth / 2;
      const stdX = center - barWidth - 3;
      const aliasX = center + 3;
      const stdY = y(standard[key]);
      const aliasY = y(alias[key]);
      return `
        <rect x="${stdX}" y="${stdY}" width="${barWidth}" height="${Math.max(0, y(0) - stdY)}" rx="5" fill="url(#barStd)"></rect>
        <rect x="${aliasX}" y="${aliasY}" width="${barWidth}" height="${Math.max(0, y(0) - aliasY)}" rx="5" fill="url(#barAlias)"></rect>
        <text class="chart-value" x="${stdX + barWidth / 2}" y="${stdY - 6}" text-anchor="middle">${pct(standard[key])}</text>
        <text class="chart-value alt" x="${aliasX + barWidth / 2}" y="${aliasY - 6}" text-anchor="middle">${pct(alias[key])}</text>
        <text class="chart-method" x="${center}" y="${height - 14}" text-anchor="middle">${label}</text>
      `;
    }).join("");
    return `<svg class="chart-svg" viewBox="0 0 ${width} ${height}" role="img" aria-label="标准问法与别名问法指标对比">
      <defs>
        <linearGradient id="barStd" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#7c6ce0"></stop><stop offset="1" stop-color="#a79af2"></stop></linearGradient>
        <linearGradient id="barAlias" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#18a77a"></stop><stop offset="1" stop-color="#75d9b6"></stop></linearGradient>
      </defs>
      ${grid}
      <line class="chart-axis-line" x1="${pad.left}" y1="${height - pad.bottom}" x2="${width - pad.right}" y2="${height - pad.bottom}"></line>
      ${bars}
    </svg>`;
  }

  function curveChart({ aria, series, xTicks, yMin = 0, yMax = 1, percent = true }) {
    const width = 640;
    const height = 240;
    const pad = { left: 44, right: 16, top: 18, bottom: 32 };
    const innerW = width - pad.left - pad.right;
    const innerH = height - pad.top - pad.bottom;
    const xs = series.flatMap((item) => item.points.map((point) => point.x));
    const xMin = Math.min.apply(null, xs);
    const xMax = Math.max.apply(null, xs);
    const y = (value) => pad.top + (1 - (value - yMin) / (yMax - yMin)) * innerH;
    const x = (value) => pad.left + (xMax === xMin ? innerW / 2 : ((value - xMin) / (xMax - xMin)) * innerW);
    const grid = [0, 0.25, 0.5, 0.75, 1].map((ratio) => {
      const value = yMin + ratio * (yMax - yMin);
      return `
      <line class="chart-grid-line" x1="${pad.left}" y1="${y(value)}" x2="${width - pad.right}" y2="${y(value)}"></line>
      <text class="chart-tick" x="${pad.left - 8}" y="${y(value) + 3}" text-anchor="end">${percent ? pct(value) + "%" : Number(value).toFixed(2)}</text>`;
    }).join("");
    const ticks = (xTicks || []).map((item) => `
      <text class="chart-method" x="${x(item.value)}" y="${height - 10}" text-anchor="middle">${escapeHtml(item.label)}</text>`).join("");
    const lines = series.map((item) => {
      const points = item.points.map((point) => `${x(point.x)},${y(point.y)}`).join(" ");
      return `<polyline points="${points}" fill="none" stroke="${item.color}" stroke-width="2.2" stroke-linejoin="round" stroke-linecap="round" stroke-dasharray="${item.dashed ? "5 4" : "0"}"></polyline>` +
        item.points.map((point) => `<circle cx="${x(point.x)}" cy="${y(point.y)}" r="3.2" fill="${item.color}" stroke="#fff" stroke-width="1.6"></circle>`).join("");
    }).join("");
    return `<svg class="chart-svg" viewBox="0 0 ${width} ${height}" role="img" aria-label="${aria}">
      ${grid}
      <line class="chart-axis-line" x1="${pad.left}" y1="${height - pad.bottom}" x2="${width - pad.right}" y2="${height - pad.bottom}"></line>
      ${lines}
      ${ticks}
    </svg>`;
  }

  function mlCurvesCard(curves) {
    if (!curves) return "";
    const cRows = Array.isArray(curves.faq_c) ? curves.faq_c : [];
    const learningRows = Array.isArray(curves.learning) ? curves.learning : [];
    const alphaRows = Array.isArray(curves.alpha) ? curves.alpha : [];
    if (!cRows.length && !learningRows.length && !alphaRows.length) return "";
    const cLabels = cRows.map((row, index) => ({ value: index, label: index % 2 === 0 || index === cRows.length - 1 ? String(row.C) : "" })).filter((item) => item.label);
    const cSeries = [
      { name: "Top-1", color: "#6d5bd0", points: cRows.map((row, index) => ({ x: index, y: row.val_top1 })) },
      { name: "Top-3", color: "#18a77a", points: cRows.map((row, index) => ({ x: index, y: row.val_top3 })) }
    ];
    const lLabels = learningRows.map((row) => ({ value: row.size, label: String(row.size) }));
    const lSeries = [
      { name: "训练集 Top-1", color: "#b8aef0", points: learningRows.map((row) => ({ x: row.size, y: row.train_top1 })) },
      { name: "验证集 Top-1", color: "#6d5bd0", points: learningRows.map((row) => ({ x: row.size, y: row.val_top1 })) },
      { name: "验证集 Top-3", color: "#18a77a", points: learningRows.map((row) => ({ x: row.size, y: row.val_top3 })) }
    ];
    const aLabels = alphaRows.filter((row) => Math.abs(row.alpha * 10 - Math.round(row.alpha * 10)) < 1e-6).map((row) => ({ value: row.alpha, label: row.alpha.toFixed(1) }));
    const aSeries = [
      { name: "未重排基线", color: "#9aa1b5", dashed: true, points: alphaRows.map((row) => ({ x: row.alpha, y: row.base_top1 })) },
      { name: "重排后 Top-1", color: "#6d5bd0", points: alphaRows.map((row) => ({ x: row.alpha, y: row.new_top1 })) }
    ];
    const legend = (items) => `<div class="metrics-legend">${items.map((item) => `<span><i style="background:${item.color}"></i>${item.name}</span>`).join("")}</div>`;
    return `
      <div class="metrics-card metrics-curves">
        <div class="metrics-card-head">
          <div><h3>本地模型曲线</h3><p class="metrics-card-sub">验证集留出；测试集不参与调参。数据由 train.py 生成。</p></div>
        </div>
        <div class="curve-grid">
          <div class="curve-cell">
            <strong>正则强度 C 扫描（FAQ Top-1 / Top-3）</strong>
            ${legend(cSeries)}
            ${curveChart({ aria: "正则强度 C 与验证集准确率曲线", series: cSeries, xTicks: cLabels })}
            <small>横轴 C，纵轴验证集准确率</small>
          </div>
          <div class="curve-cell">
            <strong>学习曲线（训练样本数 → 准确率）</strong>
            ${legend(lSeries)}
            ${curveChart({ aria: "训练样本数与准确率学习曲线", series: lSeries, xTicks: lLabels })}
            <small>横轴训练样本数，纵轴准确率；训练集曲线用于观察过拟合</small>
          </div>
          <div class="curve-cell">
            <strong>重排融合系数 α 扫描</strong>
            ${legend(aSeries)}
            ${curveChart({ aria: "重排融合系数 alpha 与 Top-1 曲线", series: aSeries, xTicks: aLabels, yMin: 0.6, yMax: 0.8 })}
            <small>α=0 只用检索分数，α=1 只用模型概率；当前取验证集最优 α</small>
          </div>
          <div class="curve-cell curve-note">
            <strong>怎么看这三张图</strong>
            <small>C 扫描看正则强弱：C 太小欠拟合、太大过拟合；学习曲线看样本是否够用，训练集与验证集差距越大越容易过拟合；α 扫描看检索分数与模型概率如何融合，当前 α=0.6 是验证集最优。</small>
          </div>
        </div>
        <p class="curve-summary">测试集：FAQ Top-1 ${pct(curves.faq_top1)}% · Top-3 ${pct(curves.faq_top3)}% · 主题准确率 ${pct(curves.topic_acc)}% · 划分 ${escapeHtml(JSON.stringify(curves.splits || {}))}</p>
      </div>`;
  }

  function renderMetrics(data) {
    const overall = data.overall || {};
    const standard = data.standard || {};
    const alias = data.alias || {};
    const dataset = data.dataset || {};
    const buckets = Array.isArray(data.confidence_buckets) ? data.confidence_buckets : [];
    const methods = Array.isArray(data.methods) ? data.methods : [];
    const feedback = data.feedback || {};
    const bucketHtml = buckets.map((bucket) => {
      const total = Number(bucket.total) || 0;
      const correct = Number(bucket.correct) || 0;
      const width = total ? Math.max(4, Math.round(correct / total * 100)) : 0;
      return `<div class="metrics-bucket">
        <span>${escapeHtml(bucket.label)}<br><strong>${correct}/${total} 命中</strong></span>
        <span class="metrics-bucket-bar"><i style="width:${width}%"></i></span>
        <em>${pct(bucket.accuracy)}%</em>
      </div>`;
    }).join("");
    const methodRows = methods.map((method) => `
      <div class="metrics-method-row${method.strategy === "char_idf" ? " is-current" : ""}">
        <strong>${escapeHtml(method.name)}${method.strategy === "char_idf" ? " · 当前" : ""}</strong>
        <b>${pct(method.top1)}%</b>
        <b>${pct(method.top3)}%</b>
      </div>
    `).join("");
    metricsBody.innerHTML = `
      <div class="metrics-dataset">
        <span class="metrics-pill">标准 FAQ <b>${Number(dataset.faq_count) || 0}</b></span>
        <span class="metrics-pill">问法样本 <b>${Number(dataset.sample_count) || 0}</b></span>
        <span class="metrics-pill">别名问法 <b>${Number(dataset.alias_count) || 0}</b></span>
        <span class="metrics-pill">留一法口径 <b>${Number(dataset.eval_sample_count) || 0}</b> 条</span>
      </div>
      <div class="metrics-kpis">
        <div class="metric-kpi"><span>Top-1 准确率</span><strong>${pct(overall.top1)}%</strong><small>第一条即命中标准 FAQ</small></div>
        <div class="metric-kpi"><span>Top-3 命中率</span><strong>${pct(overall.top3)}%</strong><small>候选区前三条内命中</small></div>
        <div class="metric-kpi"><span>MRR</span><strong>${Number(overall.mrr || 0).toFixed(4)}</strong><small>命中位置越靠前越高</small></div>
        <div class="metric-kpi"><span>标准问法 Top-1</span><strong>${pct(standard.top1)}%</strong><small>别名问法 ${pct(alias.top1)}%</small></div>
      </div>
      <div class="metrics-grid">
        <div class="metrics-card">
          <div class="metrics-card-head">
            <div><h3>检索方案对比</h3><p class="metrics-card-sub">同一数据集、同一留一法口径</p></div>
          </div>
          <div class="metrics-legend">
            <span><i style="background:#6d5bd0"></i>Top-1</span>
            <span><i style="background:#18a77a"></i>Top-3</span>
          </div>
          ${lineChart(methods)}
        </div>
        <div class="metrics-card">
          <div class="metrics-card-head">
            <div><h3>标准问法 vs 别名问法</h3><p class="metrics-card-sub">别名问法更难，是当前主要误差来源</p></div>
          </div>
          <div class="metrics-legend">
            <span><i style="background:#7c6ce0"></i>标准问法</span>
            <span><i style="background:#18a77a"></i>别名问法</span>
          </div>
          ${groupedBars(standard, alias)}
        </div>
      </div>
      <div class="metrics-grid">
        <div class="metrics-card">
          <div class="metrics-card-head">
            <div><h3>置信度分桶</h3><p class="metrics-card-sub">分数越高，Top-1 命中越稳定</p></div>
          </div>
          <div class="metrics-bucket-list">${bucketHtml}</div>
        </div>
        <div class="metrics-card">
          <div class="metrics-card-head">
            <div><h3>方案明细</h3><p class="metrics-card-sub">Top-1 / Top-3</p></div>
          </div>
          <div class="metrics-method-list">${methodRows}</div>
        </div>
      </div>
      ${mlCurvesCard(data.ml_curves)}
      <div class="metrics-card metrics-feedback">
        <div class="metrics-card-head">
          <div><h3>用户反馈</h3><p class="metrics-card-sub">来自回答下方“有帮助 / 没帮助”</p></div>
        </div>
        <div class="feedback-stats">
          <div><strong>${Number(feedback.total) || 0}</strong><span>总反馈</span></div>
          <div><strong>${Number(feedback.helpful) || 0}</strong><span>有帮助</span></div>
          <div><strong>${Number(feedback.not_helpful) || 0}</strong><span>没帮助</span></div>
          <div><strong>${feedback.total ? pct(feedback.satisfaction_rate) + "%" : "--"}</strong><span>满意率</span></div>
        </div>
      </div>
      <div class="metrics-note">
        <strong>口径：</strong>${escapeHtml(data.method_note || "留一法评估，排除当前查询本身。")}<br>
        生成时间 ${escapeHtml(data.generated_at || "-")} · 主流程是轻量检索，本地逻辑回归只做可选重排；下方面板展示正则强度 C 扫描、学习曲线与融合系数 α 扫描，而不是 loss/epoch 训练曲线。
      </div>
    `;
  }

  async function loadMetrics() {
    if (metricsLoaded) return;
    if (metricsRequest) return metricsRequest;
    metricsBody.innerHTML = '<div class="metrics-loading">正在读取评估结果…</div>';
    metricsRequest = fetch("/api/metrics")
      .then((response) => {
        if (!response.ok) throw new Error("HTTP " + response.status);
        return response.json();
      })
      .then((data) => {
        if (!data.ok) throw new Error(data.message || "评估数据不可用");
        renderMetrics(data);
        metricsLoaded = true;
      })
      .catch((error) => {
        metricsBody.innerHTML = `<div class="metrics-loading">评估数据加载失败：${escapeHtml(error.message)}<br><br>请确认已运行 tools/build_eval_dashboard.py。</div>`;
      })
      .finally(() => {
        metricsRequest = null;
      });
    return metricsRequest;
  }

  function viewFromHash() {
    const raw = String(window.location.hash || "").replace(/^#\/?/, "");
    const name = raw.split("?")[0];
    return VIEW_NAMES.includes(name) ? name : "ask";
  }

  function setView(name, options) {
    const opts = options || {};
    const next = VIEW_NAMES.includes(name) ? name : "ask";
    currentView = next;
    document.querySelectorAll(".view").forEach((section) => {
      section.classList.toggle("is-active", section.dataset.view === next);
    });
    document.querySelectorAll(".nav-tab, .side-item").forEach((tab) => {
      const isCurrent = tab.dataset.view === next;
      tab.classList.toggle("is-active", isCurrent);
      if (isCurrent) tab.setAttribute("aria-current", "page");
      else tab.removeAttribute("aria-current");
    });
    const titles = {
      ask: "智能问答", kb: "知识库浏览", eval: "效果评估", fb: "反馈统计", about: "关于本项目",
      "train-data": "数据管理", "train-config": "模型配置", "train-train": "训练管理",
      "train-models": "模型管理", "train-predict": "推理预测",
    };
    document.title = (titles[next] || "智能问答") + " · 校园 FAQ 智能助理";
    if (opts.hash !== false) {
      const hash = "#/" + next;
      if (window.location.hash !== hash) history.pushState(null, "", hash);
    }
    if (next === "kb") loadKnowledgeBase();
    if (next === "eval") loadMetrics();
    if (next === "fb") loadFeedbackPage();
    if (next.indexOf("train-") === 0) loadTrainView(next);
    if (next !== "train-train" && typeof stopTrainPolling === "function") stopTrainPolling();
    if (opts.scroll !== false) window.scrollTo({ top: 0, behavior: "auto" });
  }

  async function loadKnowledgeBase() {
    if (kbLoaded) return;
    if (kbRequest) return kbRequest;
    if (kbList) kbList.innerHTML = '<div class="page-loading">正在加载知识库…</div>';
    if (kbCount) kbCount.textContent = "正在加载知识库…";
    kbRequest = fetch("/api/kb")
      .then((response) => {
        if (!response.ok) throw new Error("HTTP " + response.status);
        return response.json();
      })
      .then((data) => {
        if (!data.ok) throw new Error(data.message || "知识库不可用");
        kbData = data;
        kbLoaded = true;
        renderKbChips();
        renderKbList();
      })
      .catch((error) => {
        if (kbList) {
          kbList.innerHTML = `<div class="page-loading">知识库加载失败：${escapeHtml(error.message)}<button class="page-retry" type="button" data-retry-kb>重试</button></div>`;
        }
        if (kbCount) kbCount.textContent = "知识库暂不可用";
      })
      .finally(() => {
        kbRequest = null;
      });
    return kbRequest;
  }

  function renderKbChips() {
    if (!kbChips || !kbData) return;
    const chips = [{ key: "all", title: "全部", count: kbData.items.length }].concat(kbData.topics || []);
    kbChips.innerHTML = chips.map((topic) => `
      <button class="kb-chip${topic.key === kbTopic ? " is-active" : ""}" type="button" data-kb-topic="${escapeHtml(topic.key)}">
        ${topic.icon ? `<span>${escapeHtml(topic.icon)}</span>` : ""}${escapeHtml(topic.title)}<em>${Number(topic.count) || 0}</em>
      </button>`).join("");
  }

  function kbMatches(item) {
    if (kbTopic !== "all" && item.topic !== kbTopic) return false;
    if (!kbQuery) return true;
    const needle = kbQuery.toLowerCase();
    return [item.question, item.answer, (item.aliases || []).join(" ")]
      .join(" ")
      .toLowerCase()
      .includes(needle);
  }

  function renderKbList() {
    if (!kbList || !kbData) return;
    const items = kbData.items.filter(kbMatches);
    if (kbCount) {
      kbCount.textContent = items.length === kbData.items.length
        ? `共 ${items.length} 条标准 FAQ`
        : `筛选出 ${items.length} 条 · 知识库共 ${kbData.items.length} 条`;
    }
    if (!items.length) {
      kbList.innerHTML = '<div class="page-empty">没有匹配的问题，换个关键词试试。</div>';
      return;
    }
    const topicTitle = {};
    (kbData.topics || []).forEach((topic) => {
      topicTitle[topic.key] = topic.title;
    });
    kbList.innerHTML = items.map((item) => `
      <article class="kb-item">
        <div class="kb-item-head">
          <span class="kb-no">FAQ ${String(item.id).padStart(2, "0")}</span>
          <span class="kb-topic">${escapeHtml(topicTitle[item.topic] || "其他")}</span>
        </div>
        <h3>${escapeHtml(item.question)}</h3>
        <p>${escapeHtml(item.answer)}</p>
        <div class="kb-item-foot">
          <span class="kb-aliases">${(item.aliases || []).length} 个同义问法</span>
          <button class="kb-ask-btn" type="button" data-kb-ask="${escapeHtml(item.question)}">去提问 →</button>
        </div>
      </article>`).join("");
  }

  async function loadFeedbackPage() {
    if (!fbSummary || !fbRecent) return;
    fbSummary.innerHTML = '<div class="fb-card"><span>总反馈</span><strong>…</strong><small>正在读取</small></div>';
    fbRecent.innerHTML = "";
    try {
      const response = await fetch("/api/feedback/stats?limit=20");
      if (!response.ok) throw new Error("HTTP " + response.status);
      const data = await response.json();
      if (!data.ok) throw new Error(data.message || "反馈数据不可用");
      renderFeedbackPage(data);
    } catch (error) {
      fbSummary.innerHTML = `<div class="page-loading">反馈数据加载失败：${escapeHtml(error.message)}<button class="page-retry" type="button" data-retry-fb>重试</button></div>`;
    }
  }

  function renderFeedbackPage(data) {
    const summary = data.summary || {};
    const total = Number(summary.total) || 0;
    fbSummary.innerHTML = `
      <div class="fb-card"><span>总反馈</span><strong>${total}</strong><small>有帮助 + 没帮助</small></div>
      <div class="fb-card"><span>有帮助</span><strong>${Number(summary.helpful) || 0}</strong><small>用户认为答得对</small></div>
      <div class="fb-card"><span>没帮助</span><strong>${Number(summary.not_helpful) || 0}</strong><small>需要补充知识</small></div>
      <div class="fb-card"><span>满意率</span><strong>${total ? pct(summary.satisfaction_rate) + "%" : "--"}</strong><small>有帮助 / 总反馈</small></div>`;
    const recent = Array.isArray(data.recent) ? data.recent : [];
    if (!recent.length) {
      fbRecent.innerHTML = '<div class="page-empty">还没有反馈记录，去问答页试试「有帮助 / 没帮助」。</div>';
      return;
    }
    fbRecent.innerHTML = recent.map((item) => `
      <div class="fb-row">
        <span class="fb-time">${escapeHtml(String(item.timestamp || "").replace("T", " ").slice(5, 16) || "-")}</span>
        <span class="fb-question" title="${escapeHtml(item.question)}">${escapeHtml(item.question || "（未记录问题）")}</span>
        <span class="fb-pill ${item.helpful ? "is-good" : "is-bad"}">${item.helpful ? "有帮助" : "没帮助"}</span>
      </div>`).join("");
  }

  function scrollToBottom(force, smooth) {
    if (!chatWindow) return;
    const nearBottom = chatWindow.scrollHeight - chatWindow.scrollTop - chatWindow.clientHeight < 120;
    if (force || nearBottom) {
      window.requestAnimationFrame(() => {
        if (smooth) {
          chatWindow.scrollTo({ top: chatWindow.scrollHeight, behavior: "smooth" });
        } else {
          chatWindow.scrollTop = chatWindow.scrollHeight;
        }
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

  function openTopicPopup(key) {
    const topic = getTopic(key);
    if (!topic || !topicPopup) return;
    setTopic(key);
    if (topicPopupTitle) topicPopupTitle.textContent = topic.title || "知识主题";
    if (topicPopupDesc) topicPopupDesc.textContent = topic.desc || "";
    if (topicPopupIcon) topicPopupIcon.textContent = topic.icon || "📚";
    if (topicPopupList) {
      topicPopupList.innerHTML = (topic.questions || []).map((question, index) => `
        <button class="topic-popup-item" type="button" data-question="${escapeHtml(question)}">
          <span class="popup-index">${String(index + 1).padStart(2, "0")}</span>
          <span class="popup-question">${escapeHtml(question)}</span>
          <span class="popup-arrow">→</span>
        </button>
      `).join("");
    }
    popupReturnFocus = document.activeElement;
    topicPopup.hidden = false;
    document.body.classList.add("popup-open");
    const first = topicPopup.querySelector(".topic-popup-item");
    if (first) first.focus();
  }

  function closeTopicPopup() {
    if (!topicPopup || topicPopup.hidden) return;
    topicPopup.hidden = true;
    document.body.classList.remove("popup-open");
    if (popupReturnFocus && typeof popupReturnFocus.focus === "function") {
      popupReturnFocus.focus();
    }
    popupReturnFocus = null;
  }

  function renderCandidates(items) {
    if (!items || !items.length) {
      return '<div class="candidate-empty"><strong>暂无候选</strong>没有找到可展示的候选问题</div>';
    }
    return items.map((item, index) => {
      const score = Number(item.score) || 0;
      const width = Math.max(0, Math.min(100, Math.round(score * 100)));
      const split = item.retrieval === "hybrid"
        ? `<span class="candidate-split">字面 ${(Number(item.tfidf_score) || 0).toFixed(2)} · 语义 ${(Number(item.semantic_score) || 0).toFixed(2)}</span>`
        : "";
      return `
        <button class="candidate-card${item.rank === 1 ? " top" : ""}" type="button"
          style="--delay:${index * 55}ms"
          data-question="${escapeHtml(item.question)}" title="点击填入提问框">
          <span class="candidate-topline">
            <span class="candidate-rank">${escapeHtml(item.rank)}</span>
            <span class="candidate-source">${escapeHtml(item.source)}</span>
            <span class="candidate-score">${score.toFixed(4)}</span>
          </span>
          <span class="candidate-question">${escapeHtml(item.question)}</span>
          ${split}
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
        <div class="assistant-avatar is-thinking">A</div>
        <div class="message-body">
          <div class="bubble assistant-bubble loading-bubble">
            <span class="typing-dots"><i></i><i></i><i></i></span>
            <span class="thinking-copy">
              <span class="thinking-text">正在思考</span>
              <span class="thinking-sub">${aiEnabled ? "检索 FAQ 并调用模型" : mlEnabled ? "检索 + 模型重排 Top-5" : "检索本地 FAQ 知识库"}</span>
            </span>
          </div>
        </div>
      </article>
    `;
  }

  function typeAnswer(target, text, gen, index, onDone) {
    if (!target || gen !== generation) return;
    const cursor = index || 0;
    if (cursor === 0) {
      target.textContent = "";
      target.classList.remove("done");
    }
    if (cursor >= text.length) {
      target.classList.add("done");
      scrollToBottom(true, false);
      if (typeof onDone === "function") onDone();
      return;
    }
    target.textContent += text.charAt(cursor);
    if (cursor % 4 === 0) scrollToBottom(false);
    window.setTimeout(() => typeAnswer(target, text, gen, cursor + 1, onDone), 16);
  }

  function revealResult(bubble, target, text, gen) {
    const slots = Array.from(bubble.querySelectorAll(".reveal-slot"));
    const answerSlot = target.closest(".reveal-slot");
    const reveal = (slot) => {
      if (!slot || gen !== generation) return;
      slot.classList.add("is-visible");
      scrollToBottom(false, true);
    };
    if (!slots.length || !answerSlot) {
      typeAnswer(target, text, gen, 0);
      return;
    }
    reveal(slots[0]);
    if (slots[1]) window.setTimeout(() => reveal(slots[1]), 180);
    window.setTimeout(() => {
      reveal(answerSlot);
      typeAnswer(target, text, gen, 0, () => {
        const after = slots.slice(slots.indexOf(answerSlot) + 1);
        after.forEach((slot, index) => {
          window.setTimeout(() => reveal(slot), 130 + index * 130);
        });
      });
    }, 360);
  }

  function resultHtml(data) {
    const score = Number(data.score) || 0;
    const width = Math.max(0, Math.min(100, Math.round(score * 100)));
    const topSource = Array.isArray(data.candidates) && data.candidates[0]
      ? data.candidates[0].source
      : "本地 FAQ";
    const sourceLabel = topSource + (data.answer_origin === "model" ? " · AI 润色" : "");
    const mlTag = data.ml && data.ml.applied
      ? `<span class="ml-pill" title="本地模型重排 Top-5 · 融合系数 α=${escapeHtml(data.ml.alpha)}${data.ml.top1_changed ? " · 已调整首选" : ""}">◈ 模型重排</span>`
      : "";
    const semanticTag = data.retrieval === "hybrid"
      ? `<span class="ml-pill semantic-pill" title="句向量语义相似度与 TF-IDF 字面分数按权重混合排序">◎ 语义混合</span>`
      : "";
    return `
      <div class="reveal-slot">
        <div class="answer-head">
          <span class="answer-label">匹配结果</span>
          ${mlTag}
          ${semanticTag}
          <span class="confidence-pill ${escapeHtml(data.level)}">${escapeHtml(data.confidence)}</span>
        </div>
      </div>
      <div class="reveal-slot">
        <div class="matched-question">
          <span class="matched-question-text"><strong>最匹配问题</strong> · ${escapeHtml(data.matched_question)}</span>
          <span class="match-source">来源 · ${escapeHtml(sourceLabel || "本地 FAQ")}</span>
        </div>
      </div>
      <div class="reveal-slot">
        <div class="answer-text typing-answer"></div>
      </div>
      ${data.message ? `<div class="reveal-slot"><div class="low-confidence-note">${escapeHtml(data.message)}</div></div>` : ""}
      <div class="reveal-slot">
        <div class="score-block">
          <div class="score-line"><span>检索相似度</span><strong>${escapeHtml(data.score_text)}</strong></div>
          <div class="score-track"><div class="score-fill" style="width:${width}%"></div></div>
          ${data.retrieval === "hybrid"
            ? `<div class="score-split">字面 ${(Number(data.tfidf_score) || 0).toFixed(2)} · 语义 ${(Number(data.semantic_score) || 0).toFixed(2)} · 混合权重 ${(Number(data.semantic_weight) || 0).toFixed(2)}</div>`
            : ""}
        </div>
      </div>
      <div class="reveal-slot">
        <div class="answer-actions">
          <button class="text-action" type="button" data-copy="1">复制回答</button>
          <span class="feedback-group" data-feedback-group>
            <button class="text-action feedback-btn" type="button" data-feedback="1">有帮助</button>
            <button class="text-action feedback-btn" type="button" data-feedback="0">没帮助</button>
          </span>
        </div>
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

  async function streamAnswer(q, loading, gen) {
    const controller = new AbortController();
    currentController = controller;
    if (stopBtn) stopBtn.hidden = false;
    let payload = null;
    let target = null;
    let text = "";
    try {
      const response = await fetch("/api/ask/stream", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          question: q,
          ai: aiEnabled ? 1 : 0,
          rerank: mlEnabled ? 1 : 0,
          history: conversationHistory.slice(-6)
        }),
        signal: controller.signal
      });
      if (!response.ok || !response.body) {
        throw new Error("HTTP " + response.status);
      }
      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      while (true) {
        const chunk = await reader.read();
        if (chunk.done) break;
        buffer += decoder.decode(chunk.value, { stream: true });
        let boundary = buffer.indexOf("\n\n");
        while (boundary >= 0) {
          const block = buffer.slice(0, boundary);
          buffer = buffer.slice(boundary + 2);
          const dataLines = block.split("\n")
            .filter((line) => line.startsWith("data:"))
            .map((line) => line.slice(5).trim());
          if (dataLines.length) {
            const event = JSON.parse(dataLines.join("\n"));
            if (event.type === "status" && loading) {
              const status = loading.querySelector(".thinking-text");
              if (status) status.textContent = event.message || "正在思考";
            } else if (event.type === "meta") {
              payload = event.payload || {};
              if (loading) {
                loading.classList.remove("loading-message");
                const avatar = loading.querySelector(".assistant-avatar");
                if (avatar) avatar.classList.remove("is-thinking");
                const bubble = loading.querySelector(".assistant-bubble");
                bubble.classList.remove("loading-bubble");
                bubble.classList.add("result-enter", "is-revealing");
                bubble.dataset.question = String(payload.question || q);
                bubble.dataset.matchedQuestion = String(payload.matched_question || "");
                bubble.dataset.answerOrigin = String(payload.answer_origin || "faq");
                bubble.dataset.aiUsed = payload.ai_used ? "1" : "0";
                bubble.innerHTML = resultHtml({ ...payload, answer: "" });
                target = bubble.querySelector(".typing-answer");
                currentStreamTarget = target;
                renderInspector(payload);
                revealResult(bubble, target, "", gen);
              }
            } else if (event.type === "delta") {
              if (target && gen === generation) {
                text += event.text || "";
                target.textContent = text;
                scrollToBottom(true, false);
              }
            } else if (event.type === "done") {
              payload = event.payload || payload;
              if (target) {
                target.textContent = text || String((payload && payload.answer) || "");
                target.classList.add("done");
              }
              return payload;
            }
          }
          boundary = buffer.indexOf("\n\n");
        }
      }
      if (payload) {
        if (target) target.textContent = text || String(payload.answer || "");
        return payload;
      }
      throw new Error("流式响应为空");
    } finally {
      if (currentController === controller) currentController = null;
      if (stopBtn) stopBtn.hidden = true;
    }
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
    scrollToBottom(true, true);

    const loading = messages.querySelector(".loading-message:last-child");
    try {
      const data = await streamAnswer(q, loading, gen);
      if (gen !== generation) return;

      if (!data || !data.ok) {
        if (loading && loading.parentNode) {
          loading.outerHTML = errorMessage((data && data.message) || "查询失败，请稍后再试。");
        }
        renderInspectorEmpty();
        return;
      }

      conversationHistory.push({ role: "user", content: String(data.question || q) });
      conversationHistory.push({ role: "assistant", content: String(data.answer || "") });
      conversationHistory = conversationHistory.slice(-6);
      if (data.ai_error) showToast("模型未返回，已回退本地答案");
      renderInspector(data);
      scrollToBottom(true, true);
    } catch (error) {
      if (gen !== generation) return;
      if (error && error.name === "AbortError") {
        const hasResult = loading && !loading.classList.contains("loading-message");
        if (!hasResult && loading && loading.parentNode) {
          loading.outerHTML = errorMessage("已停止生成，可以继续追问或重新提问。");
        }
        if (!hasResult) renderInspectorEmpty();
        showToast("已停止生成");
        return;
      }
      if (loading) {
        loading.outerHTML = errorMessage("查询失败：" + error.message + "，请确认本地服务仍在运行。");
      }
      renderInspectorEmpty();
    } finally {
      currentStreamTarget = null;
      if (stopBtn) stopBtn.hidden = true;
      if (gen === generation) {
        isAsking = false;
        sendBtn.disabled = false;
      }
    }
  }

  function clearChat(options) {
    const opts = options || {};
    if (currentController) {
      currentController.abort();
      currentController = null;
    }
    generation += 1;
    isAsking = false;
    sendBtn.disabled = false;
    if (stopBtn) stopBtn.hidden = true;
    messages.innerHTML = "";
    welcome.classList.remove("is-hidden");
    chatWindow.scrollTop = 0;
    conversationHistory = [];
    input.value = "";
    autoResize();
    renderInspectorEmpty();
    if (opts.focus !== false) input.focus();
    if (opts.notify !== false) showToast("已开始新对话");
  }

  async function sendFeedback(button) {
    const bubble = button.closest(".assistant-bubble");
    const group = button.closest("[data-feedback-group]");
    if (!bubble || !group || group.classList.contains("is-sent")) return;
    const answerText = bubble.querySelector(".answer-text");
    if (!answerText) return;
    const helpful = button.dataset.feedback === "1";
    const buttons = Array.from(group.querySelectorAll("button"));
    buttons.forEach((item) => { item.disabled = true; });
    try {
      const response = await fetch("/api/feedback", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          question: bubble.dataset.question || "",
          answer: answerText.textContent || "",
          matched_question: bubble.dataset.matchedQuestion || "",
          helpful: helpful,
          answer_origin: bubble.dataset.answerOrigin || "faq",
          ai_used: bubble.dataset.aiUsed === "1"
        })
      });
      if (!response.ok) throw new Error("HTTP " + response.status);
      group.classList.add("is-sent");
      group.dataset.selected = helpful ? "up" : "down";
      showToast(helpful ? "感谢反馈：这个回答有帮助" : "已记录：这个回答需要改进");
    } catch (error) {
      buttons.forEach((item) => { item.disabled = false; });
      showToast("反馈暂时无法提交，请稍后再试");
    }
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
    if (tab) openTopicPopup(tab.dataset.topic);
  });

  suggestionGrid.addEventListener("click", (event) => {
    const card = event.target.closest("[data-question]");
    if (card) selectQuestion(card.dataset.question);
  });

  quickMini.addEventListener("click", (event) => {
    const item = event.target.closest("[data-question]");
    if (item) selectQuestion(item.dataset.question);
  });

  if (topicPopup) {
    topicPopup.addEventListener("click", (event) => {
      if (event.target.closest("[data-popup-dismiss]")) {
        closeTopicPopup();
        return;
      }
      const questionBtn = event.target.closest(".topic-popup-item");
      if (!questionBtn) return;
      const question = questionBtn.dataset.question;
      closeTopicPopup();
      if (input) {
        input.value = question;
        autoResize();
      }
      ask(question);
    });
  }

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && topicPopup && !topicPopup.hidden) {
      closeTopicPopup();
    }
  });

  candidatePanel.addEventListener("click", (event) => {
    const card = event.target.closest("[data-question]");
    if (card) selectQuestion(card.dataset.question);
  });

  messages.addEventListener("click", (event) => {
    const feedbackBtn = event.target.closest("[data-feedback]");
    if (feedbackBtn) {
      sendFeedback(feedbackBtn);
      return;
    }
    const copyBtn = event.target.closest("[data-copy]");
    if (!copyBtn) return;
    const text = copyBtn.closest(".assistant-bubble").querySelector(".answer-text").textContent;
    copyText(text);
  });

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    ask(input.value);
  });

  if (stopBtn) {
    stopBtn.addEventListener("click", () => {
      if (currentController) currentController.abort();
    });
  }

  input.addEventListener("input", autoResize);
  input.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      ask(input.value);
    }
  });

  clearChatBtn.addEventListener("click", () => clearChat());
  newChatBtn.addEventListener("click", () => clearChat());

  async function loadAiConfig() {
    if (!aiBtn) return;
    try {
      const response = await fetch("/api/config");
      const data = await response.json();
      aiAvailable = Boolean(data.available);
      aiBtn.classList.toggle("is-unavailable", !aiAvailable);
      aiBtn.setAttribute("aria-disabled", String(!aiAvailable));
      aiBtn.title = aiAvailable
        ? "已配置 " + (data.model || "模型") + "，点击开启 AI 增强"
        : "未配置 DEEPSEEK_API_KEY，查看 README 的“可选接入大模型”";
    } catch (error) {
      aiAvailable = false;
      aiBtn.classList.add("is-unavailable");
      aiBtn.setAttribute("aria-disabled", "true");
      aiBtn.title = "无法读取模型配置";
    }
  }

  async function loadMlConfig() {
    if (!mlBtn) return;
    try {
      const response = await fetch("/api/ml/info");
      const data = await response.json();
      mlAvailable = Boolean(data.ready);
      mlAlpha = Number(data.alpha) || 0.6;
      mlBtn.disabled = !mlAvailable;
      mlBtn.classList.toggle("is-unavailable", !mlAvailable);
      mlBtn.title = mlAvailable
        ? "本地模型就绪：FAQ 意图分类 Top-3 " + Math.round(((data.metrics || {}).faq_top3 || 0) * 100) + "%，点击启用重排"
        : "尚未训练模型，先在项目目录运行 py -3 train.py";
      if (!mlAvailable) return;
      const saved =
        window.localStorage.getItem("faq_ml_rerank") === "1" ||
        new URLSearchParams(window.location.search).get("rerank") === "1";
      if (saved) window.localStorage.setItem("faq_ml_rerank", "1");
      mlEnabled = saved;
      mlBtn.classList.toggle("is-on", mlEnabled);
      mlBtn.setAttribute("aria-pressed", String(mlEnabled));
      const label = mlBtn.querySelector(".ai-btn-label");
      if (label) label.textContent = mlEnabled ? "重排已开" : "模型重排";
    } catch (error) {
      mlAvailable = false;
      mlBtn.disabled = true;
      mlBtn.classList.add("is-unavailable");
      mlBtn.title = "无法读取本地模型信息";
    }
  }

  if (mlBtn) {
    mlBtn.addEventListener("click", () => {
      if (!mlAvailable) {
        showToast("尚未训练模型，先在项目目录运行 py -3 train.py");
        return;
      }
      mlEnabled = !mlEnabled;
      mlBtn.classList.toggle("is-on", mlEnabled);
      mlBtn.setAttribute("aria-pressed", String(mlEnabled));
      const label = mlBtn.querySelector(".ai-btn-label");
      if (label) label.textContent = mlEnabled ? "重排已开" : "模型重排";
      window.localStorage.setItem("faq_ml_rerank", mlEnabled ? "1" : "0");
      showToast(mlEnabled ? "模型重排已开启：Top-5 候选按检索分与模型概率融合" : "已切回纯检索排序");
    });
  }

  if (aiBtn) {
    aiBtn.addEventListener("click", () => {
      if (!aiAvailable) {
        showToast("未配置模型 API Key，查看 README 的“可选接入大模型”");
        return;
      }
      aiEnabled = !aiEnabled;
      aiBtn.classList.toggle("is-on", aiEnabled);
      aiBtn.setAttribute("aria-pressed", String(aiEnabled));
      const label = aiBtn.querySelector(".ai-btn-label");
      if (label) label.textContent = aiEnabled ? "AI 已开" : "AI 增强";
      showToast(aiEnabled ? "AI 增强已开启，将用模型润色检索答案" : "已切回纯本地检索");
    });
  }

  if (kbSearch) {
    let kbTimer = null;
    kbSearch.addEventListener("input", () => {
      window.clearTimeout(kbTimer);
      kbTimer = window.setTimeout(() => {
        kbQuery = kbSearch.value.trim();
        renderKbList();
      }, 120);
    });
  }
  if (kbChips) {
    kbChips.addEventListener("click", (event) => {
      const chip = event.target.closest("[data-kb-topic]");
      if (!chip) return;
      kbTopic = chip.dataset.kbTopic;
      renderKbChips();
      renderKbList();
    });
  }
  if (kbList) {
    kbList.addEventListener("click", (event) => {
      if (event.target.closest("[data-retry-kb]")) {
        kbLoaded = false;
        loadKnowledgeBase();
        return;
      }
      const askBtn = event.target.closest("[data-kb-ask]");
      if (!askBtn) return;
      selectQuestion(askBtn.dataset.kbAsk);
      setView("ask");
    });
  }
  if (fbRefresh) fbRefresh.addEventListener("click", loadFeedbackPage);
  if (fbSummary) {
    fbSummary.addEventListener("click", (event) => {
      if (event.target.closest("[data-retry-fb]")) loadFeedbackPage();
    });
  }

  /* ===== 模型训练平台（数据 / 配置 / 训练 / 模型 / 推理） ===== */
  let trainState = null;
  let trainOptions = null;
  let trainKind = "tfidf_lr";
  let trainParam = "";
  let trainPollTimer = null;
  let trainLoading = false;

  function trainEl(id) { return document.getElementById(id); }

  async function trainApi(url, options) {
    const response = await fetch(url, options);
    let data = {};
    try { data = await response.json(); } catch (error) { data = {}; }
    if (!response.ok || data.ok === false) throw new Error(data.message || ("HTTP " + response.status));
    return data;
  }

  function postJson(url, payload) {
    return trainApi(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload || {}),
    });
  }

  function loadTrainView(name) {
    if (name === "train-data") {
      loadTrainState().then(renderDatasetView).catch(showTrainError);
    } else if (name === "train-config") {
      loadConfigPage();
    } else if (name === "train-train") {
      loadTrainState().then(renderTrainPage).catch(showTrainError).finally(startTrainPolling);
    } else if (name === "train-models") {
      loadModelsPage();
    }
  }

  function showTrainError(error) {
    const box = trainEl("trainResult");
    if (box) box.innerHTML = '<p class="card-note">加载失败：' + escapeHtml(error.message) + "</p>";
  }

  async function loadTrainState() {
    trainState = await trainApi("/api/train/state");
    return trainState;
  }

  function renderDatasetView() {
    const topicsEl = trainEl("trainTopics");
    const previewEl = trainEl("trainPreview");
    if (!trainState) return;
    const datasetTopics = (trainState.dataset && trainState.dataset.topics) || [];
    if (topicsEl) {
      topicsEl.innerHTML = datasetTopics.map((topic) => (
        '<span class="dataset-chip">' + escapeHtml(topic.title) + " <em>" + (topic.count || 0) + "</em></span>"
      )).join("");
    }
    if (previewEl) {
      const rows = (trainState.dataset && trainState.dataset.preview) || [];
      previewEl.innerHTML = '<div class="preview-head"><span>问题文本</span><span>FAQ</span><span>来源</span></div>' + rows.map((row) => (
        '<div class="preview-row"><span>' + escapeHtml(row.text) + "</span><span>FAQ " + escapeHtml(String(row.faq)) + "</span><span>" + (row.source === "alias" ? "同义问法" : "标准问题") + "</span></div>"
      )).join("");
    }
    const dataset = trainState.dataset || {};
    if (trainEl("dataSplitMeta")) trainEl("dataSplitMeta").textContent = "固定种子 " + (dataset.seed || 42);
    const counts = dataset.splits || {};
    const box = trainEl("splitCounts");
    if (box) {
      box.innerHTML = [
        ["train", "训练集"], ["val", "验证集"], ["test", "测试集"],
      ].map(([key, label]) => (
        '<div class="count-card"><strong>' + (counts[key] || 0) + "</strong><small>" + label + "</small></div>"
      )).join("");
    }
    const ratio = dataset.ratio || { train: 0.7, val: 0.15, test: 0.15 };
    setSplitSliders(Math.round(ratio.train * 100), Math.round(ratio.val * 100), Math.round(ratio.test * 100));
  }

  function setSplitSliders(train, val, test) {
    const pairs = [["splitTrain", train], ["splitVal", val], ["splitTest", test]];
    pairs.forEach(([id, value]) => {
      const el = trainEl(id);
      if (el) el.value = String(value);
      const label = trainEl(id + "Value");
      if (label) label.textContent = value + "%";
    });
  }

  function readSplit() {
    return {
      train: Number((trainEl("splitTrain") || {}).value || 70),
      val: Number((trainEl("splitVal") || {}).value || 15),
      test: Number((trainEl("splitTest") || {}).value || 15),
    };
  }

  function normaliseSplit(changed) {
    let parts = readSplit();
    const total = parts.train + parts.val + parts.test;
    if (total !== 100) {
      const keys = ["train", "val", "test"].filter((key) => key !== changed);
      let gap = 100 - parts[changed];
      const rest = keys.reduce((sum, key) => sum + parts[key], 0) || 1;
      keys.forEach((key, index) => {
        const value = index === keys.length - 1 ? gap : Math.round((parts[key] / rest) * gap / 5) * 5;
        parts[key] = value;
        gap -= value;
      });
    }
    setSplitSliders(parts.train, parts.val, parts.test);
    return parts;
  }

  async function runSplit() {
    const parts = normaliseSplit("train");
    const ratio = { train: parts.train / 100, val: parts.val / 100, test: parts.test / 100 };
    try {
      trainState = await postJson("/api/train/dataset", { ratio: ratio, seed: 42 });
      renderDatasetView();
      showToast("已按 " + parts.train + " / " + parts.val + " / " + parts.test + " 重新划分数据集");
    } catch (error) {
      showToast("划分失败：" + error.message);
    }
  }

  async function loadConfigPage() {
    try {
      if (!trainOptions) trainOptions = await trainApi("/api/train/options");
      const kinds = trainOptions.kinds || [];
      const box = trainEl("trainKinds");
      if (box) {
        box.innerHTML = kinds.map((kind) => (
          '<button class="model-kind' + (kind.key === trainKind ? " is-active" : "") + '" type="button" data-kind="' +
          escapeHtml(kind.key) + '"><strong>' + escapeHtml(kind.label) + "</strong><small>" + escapeHtml(kind.desc) + "</small></button>"
        )).join("");
      }
      const current = kinds.find((kind) => kind.key === trainKind) || kinds[0];
      if (current) {
        trainKind = current.key;
        trainParam = String(current.candidates[Math.floor(current.candidates.length / 2)] || "");
        const select = trainEl("paramSelect");
        if (select) {
          select.innerHTML = current.candidates.map((value) => (
            '<option value="' + value + '">' + value + "</option>"
          )).join("");
          select.value = trainParam;
        }
        if (trainEl("paramHint")) trainEl("paramHint").textContent = "候选：" + current.candidates.join(" / ");
        renderSummary(current);
      }
    } catch (error) {
      showToast("模型配置加载失败：" + error.message);
    }
  }

  function renderSummary(kind) {
    const box = trainEl("modelSummary");
    if (!box) return;
    const lines = [
      "TfidfVectorizer(analyzer='char', ngram_range=(1, 3), sublinear_tf=True, min_df=1, norm='l2')",
      "  → 字符级 TF-IDF 向量（由 375 条 FAQ 的问法样本拟合，维度 6209）",
    ];
    if (kind.key === "tfidf_lr") {
      lines.push("LogisticRegression(C=" + trainParam + ", max_iter=1000, solver='lbfgs', multi_class='multinomial')");
      lines.push("  → 概率输出 95 个 FAQ 类别，按验证集选择 C");
    } else if (kind.key === "tfidf_rf") {
      lines.push("RandomForestClassifier(n_estimators=" + trainParam + ", random_state=42, n_jobs=-1)");
      lines.push("  → 多棵决策树投票，抗噪声但可解释性弱于线性模型");
    } else {
      lines.push("KNeighborsClassifier(n_neighbors=" + trainParam + ", metric='cosine', weights='distance')");
      lines.push("  → 余弦 KNN，直接复用向量器输出");
    }
    lines.push("输出：FAQ 分类概率 → 与检索分按 α 融合重排 Top-5");
    box.textContent = lines.join("\n");
  }

  async function applyConfig() {
    try {
      trainOptions = await postJson("/api/train/config", { kind: trainKind, param: Number(trainParam) });
      showToast("配置已保存：" + trainKind + " / " + trainParam);
    } catch (error) {
      showToast("配置保存失败：" + error.message);
    }
  }

  function statusLabel(state) {
    if (state.running) return "训练中";
    if (state.status === "done") return "已完成";
    if (state.status === "stopped") return "已停止";
    if (state.status === "error") return "失败";
    return "未开始";
  }

  function renderTrainPage() {
    if (!trainState) return;
    if (trainEl("trainRunBadge")) trainEl("trainRunBadge").textContent = statusLabel(trainState);
    if (trainEl("trainStage")) trainEl("trainStage").textContent = trainState.stage || "尚未开始训练";
    const progress = Math.round((Number(trainState.progress) || 0) * 100);
    if (trainEl("trainProgress")) trainEl("trainProgress").style.width = Math.max(2, progress) + "%";
    const curve = Array.isArray(trainState.curve) ? trainState.curve : [];
    const candidates = (trainState.stages || []).find((row) => row.key === "scan");
    if (trainEl("trainProgressText")) {
      const total = (trainState.config && trainState.config.kind === "tfidf_rf") ? 3 : 7;
      const head = curve.length ? ("已扫描 " + curve.length + " 组参数") : (candidates && candidates.status === "active" ? "参数扫描中" : "进度");
      trainEl("trainProgressText").textContent = head + " · " + progress + "%";
    }
    renderTrainStages(trainState.stages || [], trainState);
    renderTrainMeta(trainState);
    if (trainEl("startTrainBtn")) trainEl("startTrainBtn").disabled = !!trainState.running;
    if (trainEl("stopTrainBtn")) trainEl("stopTrainBtn").disabled = !trainState.running;
    renderLogs(trainState.logs || []);
    renderTrainChart(curve);
    renderResultPanel(trainState.result, trainState);
  }

  function renderTrainStages(stages, state) {
    const box = trainEl("trainStages");
    if (!box) return;
    const closed = !!(state && !state.running && ["done", "stopped", "error"].indexOf(state.status) >= 0);
    const labels = { pending: closed ? "未执行" : "等待", active: "进行中", done: "完成", error: "失败", stopped: "已停止" };
    box.innerHTML = stages.map((row) => (
      '<li class="train-stage is-' + escapeHtml(row.status || "pending") + '">' +
        '<span class="ts-dot"></span>' +
        '<span class="ts-main"><b>' + escapeHtml(row.label || "") + "</b>" +
        (row.detail ? "<small>" + escapeHtml(row.detail) + "</small>" : "") +
        "</span>" +
        '<span class="ts-status">' + escapeHtml(labels[row.status] || "等待") + "</span>" +
      "</li>"
    )).join("");
  }

  function renderTrainMeta(state) {
    const box = trainEl("trainMeta");
    if (!box) return;
    const parts = [];
    if (state.running) {
      parts.push("已用 " + Number(state.seconds || 0).toFixed(1) + " s");
      parts.push("训练线程运行中");
    } else if (state.status === "done" || state.status === "stopped" || state.status === "error") {
      parts.push("总耗时 " + Number(state.seconds || 0).toFixed(1) + " s");
      if (state.finished_at) parts.push(state.finished_at);
    } else {
      parts.push("尚未开始");
    }
    box.textContent = parts.join(" · ");
  }

  function renderLogs(logs) {
    const box = trainEl("trainLogs");
    if (!box) return;
    box.innerHTML = logs.map((row) => (
      '<li class="' + (row.kind === "error" ? "is-error" : row.kind === "done" ? "is-done" : "") + '">' +
        '<time>' + escapeHtml((row.time || "").slice(11)) + "</time>" +
        (row.elapsed !== undefined ? "<em>+" + Number(row.elapsed).toFixed(1) + "s</em>" : "") +
        "<span>" + escapeHtml(row.text) + "</span>" +
      "</li>"
    )).join("");
    box.scrollTop = box.scrollHeight;
  }

  function renderTrainChart(curve) {
    const box = trainEl("trainChart");
    if (!box) return;
    if (!curve.length) {
      box.innerHTML = '<p class="card-note">开始训练后展示训练 / 验证损失曲线。</p>';
      return;
    }
    const maxLoss = Math.max.apply(null, curve.map((row) => Math.max(row.train_loss, row.val_loss))) * 1.1 || 1;
    const svg = curveChart({
      aria: "训练与验证损失曲线",
      series: [
        { name: "训练损失", color: "#6d5bd0", points: curve.map((row) => ({ x: row.step, y: row.train_loss })) },
        { name: "验证损失", color: "#e0793c", points: curve.map((row) => ({ x: row.step, y: row.val_loss })) },
      ],
      xTicks: curve.map((row) => ({ value: row.step, label: String(row.param) })),
      yMin: 0,
      yMax: maxLoss,
      percent: false,
    });
    box.innerHTML = '<div class="metrics-legend"><span><i style="background:#6d5bd0"></i>训练损失</span><span><i style="background:#e0793c"></i>验证损失</span></div>' + svg;
  }

  function renderResultPanel(result, state) {
    const box = trainEl("trainResult");
    if (!box) return;
    if (state && state.running) {
      box.innerHTML = '<p class="card-note">训练进行中，完成后自动展示验证集指标、主题准确率与模型大小…</p>';
      return;
    }
    if (!result || !Object.keys(result).length) {
      box.innerHTML = '<div class="result-grid">' +
        ["验证集 Top-1", "验证集损失", "主题准确率", "模型大小"].map((label) => (
          '<div class="result-item"><small>' + label + "</small><strong>—</strong></div>"
        )).join("") +
        '</div><p class="card-note">尚未训练，点击「开始训练」后展示结果。</p>';
      return;
    }
    const rows = [
      ["验证集 Top-1", fmtPctLocal(result.val_top1)],
      ["验证集损失", Number(result.val_loss || 0).toFixed(4)],
      ["主题准确率", fmtPctLocal(result.topic_acc)],
      ["模型大小", (result.size_kb || 0) + " KB"],
    ];
    box.innerHTML = '<div class="result-grid">' + rows.map(([label, value]) => (
      '<div class="result-item"><small>' + label + "</small><strong>" + value + "</strong></div>"
    )).join("") + "</div>" + (result.kind ? '<p class="card-note">当前模型：' + escapeHtml(result.kind) + " · 参数 " + escapeHtml(String(result.param)) + "</p>" : "");
  }

  function fmtPctLocal(value) {
    return (Number(value || 0) * 100).toFixed(1) + "%";
  }

  function startTrainPolling() {
    stopTrainPolling();
    trainPollTimer = window.setInterval(async () => {
      if (currentView !== "train-train") { stopTrainPolling(); return; }
      if (trainLoading) return;
      trainLoading = true;
      try {
        await loadTrainState();
        renderTrainPage();
        if (!trainState.running) {
          stopTrainPolling();
          if (trainState.status === "done") showToast("训练完成，新模型已自动加载，可直接在智能问答/推理预测中验证效果");
        }
      } catch (error) {
        stopTrainPolling();
      } finally {
        trainLoading = false;
      }
    }, 600);
  }

  function stopTrainPolling() {
    if (trainPollTimer) window.clearInterval(trainPollTimer);
    trainPollTimer = null;
  }

  async function startTraining() {
    try {
      await postJson("/api/train/start", {});
      await loadTrainState();
      renderTrainPage();
      startTrainPolling();
    } catch (error) {
      showToast("无法开始训练：" + error.message);
    }
  }

  async function stopTraining() {
    try {
      await postJson("/api/train/stop", {});
      await loadTrainState();
      renderTrainPage();
      showToast("已请求停止训练");
    } catch (error) {
      showToast("停止失败：" + error.message);
    }
  }

  async function loadModelsPage() {
    try {
      const data = await trainApi("/api/train/models");
      const box = trainEl("modelRows");
      if (!box) return;
      const models = data.models || [];
      if (!models.length) {
        box.innerHTML = '<p class="card-note">还没有保存的模型，先在训练管理里完成一次训练。</p>';
        return;
      }
      box.innerHTML = models.map((model) => (
        '<div class="model-row"><span class="m-name">' + escapeHtml(model.name) + "</span>" +
        '<span class="m-meta">' + (model.size_kb || 0) + " KB · " + escapeHtml(model.created || "") + "</span>" +
        (model.is_current ? '<span class="m-badge">当前使用</span>' : "") +
        '<span class="m-actions">' +
        '<button type="button" data-model-load="' + escapeHtml(model.file) + '">加载</button>' +
        '<button type="button" data-model-download="' + escapeHtml(model.file) + '">下载</button>' +
        '<button type="button" class="danger" data-model-delete="' + escapeHtml(model.file) + '">删除</button>' +
        "</span></div>"
      )).join("");
    } catch (error) {
      showToast("模型列表加载失败：" + error.message);
    }
  }

  async function saveCurrentModel() {
    const name = (trainEl("modelName") || {}).value || "";
    try {
      const data = await postJson("/api/train/models/save", { name: name });
      if (trainEl("modelName")) trainEl("modelName").value = "";
      showToast(data.message || "模型已保存");
      loadModelsPage();
    } catch (error) {
      showToast("保存失败：" + error.message);
    }
  }

  async function exportOnnxModel() {
    const name = (trainEl("onnxName") || {}).value || "";
    try {
      const data = await postJson("/api/train/onnx", { file: name });
      showToast(data.message || "ONNX 导出完成");
    } catch (error) {
      showToast("导出失败：" + error.message);
    }
  }

  async function runPrediction() {
    const question = ((trainEl("predictInput") || {}).value || "").trim();
    if (!question) { showToast("先输入一个问题"); return; }
    const box = trainEl("predictResult");
    if (box) box.innerHTML = '<p class="card-note">预测中…</p>';
    try {
      const data = await postJson("/api/train/predict", { question: question });
      if (!box) return;
      const top = (data.top3 || [])[0] || {};
      const bars = (data.top3 || []).map((row) => (
        '<div class="bar-row"><div><span>FAQ ' + escapeHtml(row.faq) + " · " + escapeHtml(row.question) + "</span>" +
        '<div class="bar-track"><div class="bar-fill" style="width:' + Math.max(2, Math.round((row.prob || 0) * 100)) + '%"></div></div></div>' +
        "<em>" + (Number(row.prob || 0) * 100).toFixed(1) + "%</em></div>"
      )).join("");
      const answer = data.answer || (top.answer || "");
      const matchedQuestion = data.matched_question || top.question || "";
      const matchedFaq = data.matched_faq || top.faq || "-";
      box.innerHTML =
        '<div class="predict-answer"><small>预测答案 · 匹配到 FAQ ' + escapeHtml(matchedFaq) + "：" + escapeHtml(matchedQuestion) + "</small>" +
        '<p>' + escapeHtml(answer || "（该问题暂无答案）") + "</p></div>" +
        '<div class="result-grid"><div class="result-item"><small>预测类别（主题）</small><strong>' + escapeHtml(data.topic || "-") + "</strong></div>" +
        '<div class="result-item"><small>Top-1 置信度</small><strong>' + (Number(data.confidence || 0) * 100).toFixed(1) + "%</strong></div></div>" +
        '<div class="bar-list">' + bars + "</div>";
    } catch (error) {
      if (box) box.innerHTML = '<p class="card-note">预测失败：' + escapeHtml(error.message) + "</p>";
    }
  }

  if (trainEl("splitTrain")) {
    ["splitTrain", "splitVal", "splitTest"].forEach((id) => {
      const el = trainEl(id);
      if (!el) return;
      el.addEventListener("input", () => {
        const label = trainEl(id + "Value");
        if (label) label.textContent = el.value + "%";
      });
      el.addEventListener("change", () => normaliseSplit(id.replace("split", "").toLowerCase()));
    });
  }
  if (trainEl("runSplitBtn")) trainEl("runSplitBtn").addEventListener("click", runSplit);
  if (trainEl("augmentToggle")) trainEl("augmentToggle").addEventListener("change", () => showToast("数据增强设置已" + (trainEl("augmentToggle").checked ? "开启" : "关闭")));
  if (trainEl("trainKinds")) {
    trainEl("trainKinds").addEventListener("click", (event) => {
      const card = event.target.closest("[data-kind]");
      if (!card) return;
      trainKind = card.dataset.kind;
      trainEl("trainKinds").querySelectorAll(".model-kind").forEach((item) => item.classList.toggle("is-active", item === card));
      const kind = (trainOptions.kinds || []).find((item) => item.key === trainKind);
      if (kind) {
        trainParam = String(kind.candidates[Math.floor(kind.candidates.length / 2)]);
        const select = trainEl("paramSelect");
        if (select) {
          select.innerHTML = kind.candidates.map((value) => '<option value="' + value + '">' + value + "</option>").join("");
          select.value = trainParam;
        }
        renderSummary(kind);
      }
    });
  }
  if (trainEl("paramSelect")) trainEl("paramSelect").addEventListener("change", () => {
    trainParam = trainEl("paramSelect").value;
    const kind = ((trainOptions || {}).kinds || []).find((item) => item.key === trainKind);
    if (kind) renderSummary(kind);
  });
  if (trainEl("applyConfigBtn")) trainEl("applyConfigBtn").addEventListener("click", applyConfig);
  if (trainEl("startTrainBtn")) trainEl("startTrainBtn").addEventListener("click", startTraining);
  if (trainEl("stopTrainBtn")) trainEl("stopTrainBtn").addEventListener("click", stopTraining);
  if (trainEl("saveModelBtn")) trainEl("saveModelBtn").addEventListener("click", saveCurrentModel);
  if (trainEl("exportOnnxBtn")) trainEl("exportOnnxBtn").addEventListener("click", exportOnnxModel);
  if (trainEl("predictBtn")) trainEl("predictBtn").addEventListener("click", runPrediction);
  if (trainEl("predictInput")) trainEl("predictInput").addEventListener("keydown", (event) => {
    if (event.key === "Enter" && (event.metaKey || event.ctrlKey)) runPrediction();
  });
  if (trainEl("modelRows")) {
    trainEl("modelRows").addEventListener("click", async (event) => {
      const loadBtn = event.target.closest("[data-model-load]");
      const downloadBtn = event.target.closest("[data-model-download]");
      const deleteBtn = event.target.closest("[data-model-delete]");
      try {
        if (loadBtn) {
          const data = await postJson("/api/train/models/load", { file: loadBtn.dataset.modelLoad });
          showToast(data.message || "模型已加载");
          loadModelsPage();
        } else if (downloadBtn) {
          window.open("/api/train/models/download?file=" + encodeURIComponent(downloadBtn.dataset.modelDownload), "_blank");
        } else if (deleteBtn) {
          if (!window.confirm("确定删除该模型文件？")) return;
          const data = await postJson("/api/train/models/delete", { file: deleteBtn.dataset.modelDelete });
          showToast(data.message || "模型已删除");
          loadModelsPage();
        }
      } catch (error) {
        showToast("操作失败：" + error.message);
      }
    });
  }

  setTopic(activeTopic, { notify: false });
  renderInspectorEmpty();
  autoResize();
  loadAiConfig();
  loadMlConfig();

  window.addEventListener("hashchange", () => setView(viewFromHash(), { hash: false }));
  window.addEventListener("popstate", () => setView(viewFromHash(), { hash: false }));

  const startupParams = new URLSearchParams(window.location.search);
  const startView = startupParams.get("metrics") === "1" ? "eval" : viewFromHash();
  setView(startView, { hash: false });

  const initialQuestion = startupParams.get("q");
  if (initialQuestion) {
    input.value = initialQuestion;
    autoResize();
    setView("ask", { hash: false });
    window.setTimeout(() => ask(initialQuestion), 260);
  } else if (startView === "ask") {
    input.focus();
  }

  if ("serviceWorker" in navigator) {
    window.addEventListener("load", () => {
      navigator.serviceWorker.register("/sw.js").catch(() => {});
    });
  }
})();
