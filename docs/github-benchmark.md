# GitHub 同类项目调研与对标报告

> 调研日期：2026-12-10  
> 调研对象：校园 FAQ、轻量检索问答、校园 RAG 与知识库问答  
> 数据来源：GitHub Search API + 各仓库 README + 顶层目录结构；star 数为调研时快照，后续会变化。  
> 说明：本报告只做方案与工程对比，不复制无 License 仓库的代码；star 数不代表代码质量，低 star 但结构清晰的项目同样纳入参考。

## 1. 调研方法

使用 GitHub Search API 检索以下关键词组合：

- `campus FAQ chatbot`
- `FAQ question answering system`
- `FAQ RAG FastAPI`
- `campus assistant RAG`
- `RAG question answering`
- 中文关键词：校园问答、学生手册、知识库问答、FAQ 检索

筛选标准：

1. 与“校园/教务/学生手册 FAQ”直接相关；
2. 或采用“FAQ 检索 + 相似度 + Web/API”的轻量路线，和当前项目技术选型接近；
3. 或属于平台型 RAG 产品，能提供产品形态参考；
4. 优先选择 README 完整、目录结构清晰、近期仍有更新的仓库。

本轮没有克隆并运行所有仓库，因此不对其“实际可用性”做绝对判断；技术判断以 README、目录结构和公开代码组织为依据。

## 2. 结论先行

### 2.1 我们当前所处的位置

当前项目不是“玩具级 FAQ 脚本”，而是一套完成度较高的课程项目：

- 数据：95 条标准 FAQ、377 条检索样本、282 条别名问法（2026-12-12 已扩充为 375/1497/1122，本文指标为扩充前基线）；
- 检索：字符级 + IDF 加权 + 余弦相似度，无重型依赖；
- 指标：留一法 Top-1 **81.17%**、Top-3 **94.69%**、MRR **0.8714**（95 条 FAQ 基线；扩库后为 64.60% / 85.30% / 0.7417）；
- 细分：标准问法 Top-1 **93.68%**，别名问法 Top-1 **76.95%**；
- 交互：多视图 App 式页面（问答 / 知识库 / 评估 / 反馈 / 关于）、Top-3 可解释候选、来源标签、豆包式逐段显示；
- 评估：内置“效果评估”页，含方案对比曲线、标准/别名对比、置信度分桶，以及本地模型的 C 扫描 / 学习曲线 / α 扫描；
- 生成：可选 DeepSeek 润色，检索答案仍是事实来源；
- 交付：GitHub、PPT、报告、演示脚本、打包文件。

与多数低 star 校园 FAQ 仓库相比，我们的**知识库浏览、效果评估页、可解释候选、真实模型可选接入**是明显优势。

### 2.2 真正的差距（调研时）

不是“模型不够大”，而是产品闭环还缺几块（下列 P0/P1/P2 已在 2026-12-11 落地，详见 `docs/p2-evaluation.md`）：

1. **会话记忆**：当前模型只看到当前问题和检索答案，不能处理“那需要什么材料？”这类指代；
2. **查询归一化**：校园简称、错别字、全半角、口语化表达没有系统处理，别名 Top-1 只有 76.95%；
3. **反馈闭环**：用户点了“没帮助”之后没有数据留下来，无法做误差分析；
4. **真实流式**：当前是前端模拟逐字，不是模型 SSE 流；
5. **知识运营**：FAQ 仍靠 CSV 手工维护，没有导入、校验、重复检测和审核队列；
6. **部署与合规**：没有 Docker/PWA、登录、审计、License 声明。

### 2.3 不建议走的路

不建议为了“看起来像企业级”而直接堆：

- Milvus + MySQL + LangGraph + OCR + 人工审核后台；
- Electron 桌面壳；
- 大模型微调 / CNN 精排；
- 多 Agent 编排。

这些会增加部署失败概率，削弱我们“轻量、可解释、低依赖、能现场跑”的答辩优势。当前数据规模下，字符 IDF + 余弦仍然是合理主线。

## 3. 同类项目分层

### 3.1 直接竞品：校园 FAQ / 校园 RAG

| 项目 | Stars | License | 技术栈与特点 | 最值得借鉴 |
|---|---:|---|---|---|
| [HuanMoovo/campus-agent](https://github.com/HuanMoovo/campus-agent) | 1 | Apache-2.0 | Electron + Vue 3 + FastAPI；本地优先，Ollama/Chroma 可选，PWA，流式/停止生成、来源片段、回答操作 | 产品化交互、来源片段、流式与停止生成 |
| [liweisi91010/Campus-AI-RAG](https://github.com/liweisi91010/Campus-AI-RAG) | 11 | 未声明 | FastAPI + Streamlit + MySQL + Milvus；学生手册、人工审核、违禁词、关键词/错别字映射 | 审核流程、错别字/别名映射、知识入库 |
| [kotorikajsu-stack/campus-affairs-assistant](https://github.com/kotorikajsu-stack/campus-affairs-assistant) | 0 | 未声明 | FastAPI + LangGraph + Milvus + Qwen；意图路由、Guardrails、SSE、OCR/MinerU | 护栏、流程型问答、SSE |
| [GiovaneIwamoto/campus-docs-assistant](https://github.com/GiovaneIwamoto/campus-docs-assistant) | 25 | MIT | Python；LLM + agents + RAG，校园文档问答，Web 界面 | 文档型 RAG 的产品结构 |
| [YTZ-create/beijing-union-university-skill](https://github.com/YTZ-create/beijing-union-university-skill) | 2 | MIT + 非商业附加条款 | `SKILL.md` + `references/`；40+ 新生 FAQ、来源可核实、按主题组织 | 知识组织、带来源回答、触发词设计 |

### 3.2 轻量 FAQ 检索：和我们的技术路线最接近

| 项目 | Stars | License | 技术栈与特点 | 最值得借鉴 |
|---|---:|---|---|---|
| [itxmjr/AskFAQ](https://github.com/itxmjr/AskFAQ) | 0 | MIT | FastAPI + Next.js + scikit-learn；TF-IDF + cosine，JSON 知识库，API-first | 前后端分离、API 设计、知识库 JSON 化 |
| [Ajinkyawagh4846/FAQ-Chatbot-CampusAssist](https://github.com/Ajinkyawagh4846/FAQ-Chatbot-CampusAssist) | 1 | 未声明 | Streamlit + TF-IDF + cosine；108 FAQ、拼写纠错、测试 | 拼写纠错、测试用例、FAQ 分类 |
| [WenRichard/Customer-Chatbot](https://github.com/WenRichard/Customer-Chatbot) | 313 | MIT | TF-IDF 召回 + CNN 精排；闲聊/FAQ 路由、倒排索引 | 召回+重排、模式路由 |
| [MrJay10/banking-faq-bot](https://github.com/MrJay10/banking-faq-bot) | 53 | 未声明 | TF-IDF + SVM 分类 + cosine；Top-5 候选、debug 模式 | 分类缩小候选集、Top-K 展示 |
| [mattjunior039/CampusAIAssistantTutorial](https://github.com/mattjunior039/CampusAIAssistantTutorial) | 4 | MIT | Notebook；TF-IDF → SentenceTransformers → FAISS → Ollama | 技术演进叙事、教学型实验设计 |

### 3.3 平台参考：不直接对标

| 项目 | Stars | 说明 |
|---|---:|---|
| [labring/FastGPT](https://github.com/labring/FastGPT) | 30k+ | 知识库 + 工作流 + 多模型接入的平台型产品；适合看产品形态，不适合课程项目照搬 |

## 4. 重点仓库拆解

### 4.1 `campus-agent`：产品化最完整

**定位**：本地优先的校园问答工作台，Electron 桌面壳 + Vue 3 + FastAPI，可离线运行。

**值得学习**：

- 流式回答、停止生成、断流提示；
- 回答附“来源片段”，不只是给一个答案；
- 回答可信度标记：演示数据、降级检索、联网来源；
- 会话导出、历史恢复、重新生成、反馈；
- PWA/桌面打包，真正接近“可交付产品”。

**不照搬**：Electron 桌面壳和复杂设置页对课程项目过重；我们保留 Web App 即可。

### 4.2 `Campus-AI-RAG`：运营闭环最完整

**定位**：基于学生手册/教务文件的高校 AI 问答助手。

**值得学习**：

- Markdown 知识文档入库；
- 中文分词、关键词识别、错别字/别名映射；
- 人工审核 + 违禁词快速审核两种模式；
- MySQL 保存问答记录、知识片段、审核状态；
- Milvus 向量检索 + 大模型生成。

**不照搬**：MySQL + Milvus + Streamlit 多服务部署，对课程演示是负担；但“错别字映射”和“审核状态”非常适合做成轻量版。

### 4.3 `campus-affairs-assistant`：Agent 与护栏最完整

**定位**：教务政策问答 + 办事流程引导 + 材料核验 + 权限隔离。

**值得学习**：

- LangGraph 按意图进入不同教务流程；
- Guardrails：输入拦截、业务范围、隐私保护；
- SSE 流式输出；
- OCR/MinerU 文档解析；
- 本地 Milvus Lite + Qwen 本地模型。

**不照搬**：LangGraph、Milvus、OCR、Qwen 本地部署会让项目变重；可只借鉴“业务边界+隐私拦截”的轻量规则。

### 4.4 `AskFAQ` / `CampusAssist`：轻量路线的最直接参照

**AskFAQ**：

- FastAPI + Next.js 前后端分离；
- scikit-learn TF-IDF + cosine；
- JSON 知识库 + API-first；
- 有 categories/suggestions 接口。

**CampusAssist**：

- Streamlit + TF-IDF + cosine；
- 108 FAQ、9 个分类；
- 基础拼写纠错、NLTK 预处理、测试用例；
- 结构简单，适合课程项目。

**结论**：这两类项目验证了“轻量检索 FAQ”的可行性；我们的页面、评估和模型润色已经更强，短板在运营与查询预处理。

### 4.5 `Customer-Chatbot` / `banking-faq-bot`：召回与排序思路

- `Customer-Chatbot`：TF-IDF 召回 + CNN 精排，闲聊/FAQ 路由；说明“召回+重排”是常见架构，但我们的数据量不需要 CNN。
- `banking-faq-bot`：先用 SVM 分类缩小范围，再 cosine 选 Top-5；适合类别多的 FAQ，但会引入分类误差。

**可借鉴**：Top-K 候选、debug/解释视图；**不借鉴**：CNN/SVM 增加训练与依赖。

## 5. 与当前项目的对比矩阵

| 维度 | 当前项目 | 同类项目共性 | 判断 |
|---|---|---|---|
| 知识规模 | 95 FAQ / 377 样本 / 282 别名 | 40–108 FAQ，或整本学生手册 | 课程项目足够；文档型知识仍缺 |
| 检索 | 字符 + IDF + 余弦，无重型依赖 | TF-IDF、embedding、Milvus、混合检索 | 当前规模下我们的路线更稳 |
| 生成 | 可选 DeepSeek 润色，检索答案为准 | RAG + Qwen/LongCat/OpenAI | 方向一致，我们更轻 |
| 多轮 | 最近 3 轮 history 传入提示词，指代问法结合上一轮检索 | 多数有 memory | 已补齐基础多轮 |
| 解释 | Top-3、来源标签、相似度、置信度 | 少数有来源片段 | **我们的优势** |
| 评估 | 内置面板：Top-1/3、MRR、分桶、方案对比 | 多数没有系统评估 | **明显优势** |
| 运营 | CSV 手工维护 | 导入、审核、违禁词、反馈 | **明显差距** |
| 交互 | 多视图 App 式、逐段显示、AI 开关 | 聊天页/Streamlit | 我们更强 |
| 部署 | Python + FastAPI + 临时隧道 | Docker/Electron/PWA | 我们更易跑，产品化较弱 |
| License | 尚未声明 | MIT/Apache-2.0/无 License 混合 | 建议补 LICENSE |

## 6. 建议路线

### P0：1–2 天，优先补“问答闭环”

| 事项 | 改动 | 验收 |
|---|---|---|
| 会话记忆 | `/api/ask` 接收最近 3 轮 `history`；`build_messages` 增加 history 参数，只用于指代消解，明确“不得新增事实” | “那需要什么材料？”能结合上一轮；无历史时行为不变 |
| 查询归一化 | 新增 `data/query_aliases.json`，处理校园简称、错别字、全半角；检索前归一化 | 别名 Top-1 相对当前 76.95% 有提升；原有测试全过 |
| 反馈闭环 | 新增 `/api/feedback`，写 `data/feedback.jsonl`；结果卡增加“有帮助/没帮助” | 反馈可落盘；反馈统计页能看到满意度 |

> 2026-12-11 状态：P0 三项均已落地，P1 的 SSE/停止、CSV 导入/审核、轻量护栏也已实现；并补齐本地训练模型与可复现数据划分（`train.py`、`src/ml.py`）。新增 `src/normalizer.py`、`data/query_aliases.json`、`POST /api/ask` 多轮 history、`POST /api/feedback`、`/api/ask/stream`、`/admin` 和 `src/guardrails.py`；归一化后 Top-1 81.17%、Top-3 94.69%、MRR 0.8714。本地模型在测试集上 FAQ Top-1 61.05% / Top-3 74.74%、主题准确率 82.11%，重排 Top-1 74.74% → 76.84%；43 项测试通过。

### P1：2–4 天，提升演示完成度

| 事项 | 改动 | 风险 |
|---|---|---|
| 真实 SSE 流式 | 新增 `/api/ask/stream`，前端 `fetch` + `ReadableStream`；保留非流式回退 | 需要处理断流、超时、停止生成 |
| 入库/审核 | CSV 上传、字段校验、重复检测、待审核列表；先不做 Milvus | 后台页面工作量较大 |
| 轻量护栏 | 隐私信息、超范围问题、提示注入拦截；返回统一拒答文案 | 规则过严会误伤正常问题 |

### P2：已完成（2026-12-11）

- 混合检索（BM25/双字 IDF）：已做离线对比，生产仍保留字符 + IDF；
- Docker/PWA、管理审计与 MIT License 已加入；
- 文档型知识（学生手册 PDF/Markdown）入库与登录权限体系仍留作后续。

## 7. License 与引用注意

| 项目 | License | 能否复制代码 |
|---|---|---|
| `campus-agent` | Apache-2.0 | 可以，保留 NOTICE/版权信息 |
| `AskFAQ` | MIT | 可以，保留版权与许可声明 |
| `Customer-Chatbot` | MIT | 可以，保留版权与许可声明 |
| `campus-docs-assistant` | MIT | 可以，保留版权与许可声明 |
| `Campus-AI-RAG` | 未声明 | **不要复制代码**，只借鉴思路 |
| `campus-affairs-assistant` | 未声明 | **不要复制代码**，只借鉴思路 |
| `CampusAssist` | 未声明 | **不要复制代码**，只借鉴思路 |
| `banking-faq-bot` | 未声明 | **不要复制代码**，只借鉴思路 |
| `beijing-union-university-skill` | MIT + 非商业附加条款 | 非商业场景可用，需遵守附加条款 |

本报告中的仓库名、技术栈和指标仅用于课程研究对比；不将第三方仓库包装成自己的实现。

## 8. 调研限制

- star 数和更新时间是 2026-12-10 的 GitHub API 快照，后续会变化；
- 未逐一克隆运行，无法保证每个仓库在当前 Windows/Python 环境可启动；
- 部分仓库 star 很低，但结构清晰、与本项目接近，仍值得参考；
- “同类”是技术与场景相似，不是教学质量或学术水平评价。

## 9. 参考资料

- [HuanMoovo/campus-agent](https://github.com/HuanMoovo/campus-agent)
- [liweisi91010/Campus-AI-RAG](https://github.com/liweisi91010/Campus-AI-RAG)
- [kotorikajsu-stack/campus-affairs-assistant](https://github.com/kotorikajsu-stack/campus-affairs-assistant)
- [GiovaneIwamoto/campus-docs-assistant](https://github.com/GiovaneIwamoto/campus-docs-assistant)
- [itxmjr/AskFAQ](https://github.com/itxmjr/AskFAQ)
- [Ajinkyawagh4846/FAQ-Chatbot-CampusAssist](https://github.com/Ajinkyawagh4846/FAQ-Chatbot-CampusAssist)
- [WenRichard/Customer-Chatbot](https://github.com/WenRichard/Customer-Chatbot)
- [MrJay10/banking-faq-bot](https://github.com/MrJay10/banking-faq-bot)
- [mattjunior039/CampusAIAssistantTutorial](https://github.com/mattjunior039/CampusAIAssistantTutorial)
- [YTZ-create/beijing-union-university-skill](https://github.com/YTZ-create/beijing-union-university-skill)
- [labring/FastGPT](https://github.com/labring/FastGPT)
