# FAQ问答系统项目

[![CI](https://github.com/aurora-smw/faq-qa-system/actions/workflows/ci.yml/badge.svg)](https://github.com/aurora-smw/faq-qa-system/actions/workflows/ci.yml)

本项目用于实现自然语言处理方向的大作业：基于FAQ知识库的智能问答系统。

## 1. 项目简介

本项目采用**检索式问答**方案：在字符级 TF-IDF 字面通道之上，叠加 BGE 中文句向量（sentence-BERT 架构）与自训 BiLSTM+Attention 孪生网络做语义检索，三路加权融合后返回 Top-3 可解释候选；分类模型与重排为可选增强，全部组件可降级运行。

当前版本提供：

- 校园教务FAQ知识库
- 数据加载与别名扩展模块
- 轻量级FAQ检索模块
- 命令行交互Demo
- 基于 FastAPI 的深色侧边栏工作台（智能问答 / 知识库 / 效果评估 / 反馈统计 / 关于 + 训练平台 5 页）
- 本地模型训练平台：数据管理（70/15/15 划分）、模型配置（LR / RF / KNN 选参）、训练管理（5 阶段步骤条、后台训练、实时日志与耗时、损失曲线、可停止）、模型管理（保存 / 加载 / 下载 / 删除 / ONNX 导出）、推理预测（问题 → 类别 + Top-3 置信度）
- 内置“效果评估”页：方案对比曲线、标准/别名对比、置信度分桶、本地模型曲线
- 大作业实施建议、报告材料与答辩 PPT 文案

## 在线访问

- GitHub 仓库：<https://github.com/aurora-smw/faq-qa-system>
- 在线演示：默认在本机运行；需要公网临时链接时，用 `cloudflared tunnel --url http://127.0.0.1:7860` 现开一条隧道（域名每次不同，关机或关闭隧道即失效）

> 在线演示依赖本地服务与临时隧道，若链接失效，可在项目目录运行 `py -3 web_demo.py`，然后访问 `http://127.0.0.1:7860/`。

- 演示视频（58 秒，3.0 MB）：[demo/FAQ-demo-58s.mp4](demo/FAQ-demo-58s.mp4)
- 最终演讲 PPT（12 页）：[FAQ-defense-final-submission.pptx](FAQ-defense-final-submission.pptx)

## 同类项目调研

GitHub 同类校园 FAQ、轻量检索与 RAG 项目的对比、可借鉴点和改进路线，见 [docs/github-benchmark.md](docs/github-benchmark.md)。

## 2. 项目结构

```text
faq-qa-system/
├─ app.py                      # 命令行演示入口
├─ web_demo.py                 # FastAPI Web演示入口（含 SSE、反馈、后台管理、PWA 路由）
├─ train.py                    # 本地训练：数据划分 + FAQ/主题分类 + 重排评估
├─ configure_ai.ps1            # 本地隐藏输入 DeepSeek Key 并重启
├─ Dockerfile                  # 容器镜像
├─ docker-compose.yml          # 一键启动 Compose 配置
├─ .dockerignore
├─ LICENSE                     # MIT License
├─ web_static/
│  ├─ app.css                  # 玻璃拟态多视图页面样式
│  ├─ app.js                   # 聊天、主题切换、候选区、视图路由与知识库/评估/反馈页交互
│  ├─ manifest.webmanifest     # PWA 清单
│  ├─ sw.js                    # Service Worker 应用壳缓存
│  └─ icons/                   # PWA 192/512/180 图标
├─ scripts/
│  ├─ train_siamese.py         # 训练孪生网络句向量（CPU）
│  ├─ eval_semantic.py         # 对比字面/孪生/预训练句向量的检索效果
│  └─ download_sbert.py        # 下载 BGE small zh 句向量模型
├─ evaluate.py                 # 数据规模与留一法评估脚本
├─ tools/
│  └─ build_eval_dashboard.py  # 生成效果评估页数据
├─ requirements.txt            # 依赖列表
├─ requirements-ml.txt         # 可选：scikit-learn + torch + sentence-transformers（本地训练/语义检索）
├─ .env.example                # 可选模型配置示例（不含真实 Key）
├─ README.md                   # 项目说明
├─ tests/
│  ├─ test_retriever.py        # 检索器单元测试
│  ├─ test_normalizer.py       # 查询归一化与别名规则测试
│  ├─ test_memory_feedback.py  # 多轮上下文、提示词与反馈测试
│  ├─ test_guardrails.py       # 隐私、注入、超范围护栏测试
│  ├─ test_admin.py            # 导入去重与管理审计测试
│  ├─ test_llm.py              # 可选模型适配与回退测试
│  └─ test_ml.py               # 数据划分与模型重排测试（无 sklearn 时跳过）
├─ data/
│  ├─ faq_knowledge_base.csv   # FAQ知识库
│  ├─ query_aliases.json       # 校园简称/口语/错别字归一化规则
│  ├─ eval_dashboard.json      # 效果评估页数据
│  ├─ pending_faqs.json        # 后台导入待审核（运行时生成）
│  ├─ splits/                  # 训练/验证/测试划分（train.py 生成）
│  └─ models/                  # 本地模型 faq_clf.joblib 与 metrics.json
├─ docs/
│  ├─ task-book.md
│  ├─ report-template.md
│  ├─ implementation-plan.md
│  ├─ environment-status.md
│  ├─ project-report-draft.md
│  └─ ppt-outline.md
└─ src/
   ├─ __init__.py
   ├─ data_utils.py            # 数据加载与扩展
   ├─ normalizer.py            # 校园简称、口语、错别字归一化
   ├─ guardrails.py            # 隐私、提示注入、超范围轻量护栏
   ├─ experiments.py           # 检索方案对比实验
   ├─ llm.py                   # 可选 OpenAI 兼容模型适配与回退
   ├─ ml.py                    # 本地模型加载与 Top-5 重排（可选）
   └─ retriever.py             # 轻量FAQ检索器
```

## 3. 环境准备

建议使用 Python 3.9 及以上版本。

安装依赖：

```bash
py -3 -m pip install -r requirements.txt
```

## 4. 运行方式

### 命令行版

```bash
py -3 app.py
```

### 数据统计脚本

```bash
py -3 evaluate.py
```

### 单元测试

```bash
py -3 -m unittest discover -s tests -v
```

当前覆盖：标准问法精确命中、口语化改写、Top-3 FAQ 去重、停用词过滤、无关问题低置信度、查询归一化、多轮指代、反馈写读、隐私/注入/超范围护栏、后台导入去重与操作审计、数据划分与模型重排、语义混合打分，共 71 项（Web 页面与接口 15 项、本地模型 5 项、训练平台 12 项、语义检索 6 项、孪生分词与指定数据集 7 项）。未安装 scikit-learn 时，模型相关 5 项与训练平台推理 2 项会自动跳过，其余 60 项照常通过。GitHub Actions（`.github/workflows/ci.yml`）会在 push / PR 时于 Python 3.9 与 3.11 上自动跑全部测试和 `evaluate.py`。

### Web Demo

```bash
py -3 web_demo.py
```

启动后，在浏览器访问：

```text
http://127.0.0.1:7860/
```

安装为桌面/手机应用：用 Chrome 或 Edge 打开页面，地址栏“安装”即可；页面会通过 `/manifest.webmanifest` 与 `/sw.js` 注册 PWA。Service Worker 只缓存页面壳和图标，不缓存 `/api/` 问答接口。

### 公网演示（可选）

隧道或公网部署前，务必设置管理令牌并保留限流：

```bash
# Git Bash
FAQ_ADMIN_TOKEN='换成你自己的随机口令' FAQ_RATE_LIMIT=60 py -3 web_demo.py
```

- `FAQ_ADMIN_TOKEN`：设置后 `/admin` 的写操作与 `/api/admin/*` 必须携带 `X-Admin-Token`，否则 403；不设置时仅适合本机演示（启动日志会打印警告）。
- `FAQ_RATE_LIMIT`：每个 IP 每分钟允许的问答次数，默认 60，设为 `0` 关闭。超限返回 429 + `Retry-After`。
- `GET /api/health`：返回 `status`、`version`、`uptime_s`、`faq_count`、`admin_auth`、`rate_limit_per_min`、`ai_ready`、`ml_ready`，可用于隧道探活。
- 文本响应（含 163 KB 的首页）启用 GZip，SSE 流式响应 `text/event-stream` 不压缩，保证逐字输出。

Docker 方式（需要本机已安装 Docker Desktop）：

```bash
docker compose up --build
```

容器内以 `0.0.0.0:7860` 启动；`.env` 不会进入镜像，可通过 Compose 环境变量注入。若只构建镜像：

```bash
docker build -t faq-qa-system .
docker run --rm -p 7860:7860 faq-qa-system
```

可测试的问题示例（也可以点击页面左侧主题分类与快捷问题）：

- 成绩在哪里看？
- 学生证丢了怎么补办？
- 宿舍坏了怎么报修？
- 自习室怎么预约？
- 就业推荐表怎么弄？
- 心理咨询怎么预约？

输入 `quit` 或 `exit` 可退出命令行程序。

### 页面预览

![FAQ Web Demo](docs/ui-preview.png)

![知识库浏览页](docs/kb-preview.png)

![本地模型重排](docs/ml-preview.png)

![训练平台 · 数据管理](docs/train-data.png)

![训练平台 · 训练管理](docs/train-done.png)

### 最新页面交互说明

- 左侧为深色侧边栏：问答中心（智能问答 / 知识库）、效果与反馈（效果评估 / 反馈统计）、模型训练（数据管理 / 模型配置 / 训练管理 / 模型管理 / 推理预测）、系统（关于本项目 / 管理后台），点击切换对应界面；地址栏 hash（如 `#/kb`、`#/train-train`）可直达、可刷新、可后退。
- 问答页采用“左侧知识主题 + 中间问答区 + 右侧可解释检索区”的三栏 App 布局，配合整体深色侧边栏，带浅蓝灰渐变与玻璃拟态效果。
- 页面初始状态不自动生成答案，中间显示欢迎页和当前主题的 4 个示例问题，右侧候选区保持空白。
- 点击主题时，示例问题和主题高亮同步切换；点击示例或热门快捷问题时，只把问题填入提问框，不会立即查询。
- 用户点击发送后，系统才会生成问答对话；答案采用逐字生成，并加入参考豆包的“思考中”三点动画、消息入场和光标效果。
- 匹配结果按“标题 → 最匹配问题 → 答案 → 相似度 → 操作”从上到下逐段展开，避免整张卡片瞬间出现。
- 连续提问会保留上一轮问答，形成多轮历史记录；最近 6 条消息作为上下文，`那/这个/它/还/再` 等指代问法会先结合上一轮问题检索，避免“那需要什么材料”丢失主语。
- 每条回答下方提供“有帮助 / 没帮助”，写入本地 `data/feedback.jsonl`；“反馈统计”页展示总反馈、满意率和最近 20 条记录。
- 回答通过 `/api/ask/stream` 真实 SSE 分片返回，页面边收边显示；生成中可点击“停止”，停止后保留已生成内容。
- 提问前会做隐私、提示注入和明显超范围请求的轻量拦截，被拦截时不会检索或调用模型。
- 右侧独立展示最高相似度、置信度标签和 Top-3 候选问题；点击候选问题可填入输入框继续追问。
- 点击左侧「知识主题」会弹出该主题的快捷问题清单（每类 20 条），点击任一问题即收起弹窗并直接提问，支持 Esc 与点击遮罩关闭。
- 匹配结果旁显示“来源 · 标准问法 / 扩展问法”，让答案的命中依据更直观。
- 检索前会做全半角/大小写/标点归一化，并通过 `data/query_aliases.json` 处理“成绩在哪看”“寝室”“饭卡”“咋办”等校园简称和口语表达。
- 顶部“模型重排”按钮默认关闭；开启后检索 Top-5 候选会经本地模型打分，与检索相似度按 α=0.6 融合，回答卡片显示“◈ 模型重排”徽标，模型缺失时按钮自动禁用。
- 移动端把知识主题压缩为顶部横向标签，输入框固定在底部，并预留安全区，窄屏下也能连续提问。
- 页面提供“清除对话”按钮，可清空问答历史、候选区和输入框，恢复欢迎页。
- “知识库”页按主题 chips 筛选，支持按问题/答案/别名关键词搜索；卡片上的“去提问”会跳回问答页并填入问题。
- “关于”页汇总系统能力、检索指标与常用接口，便于现场讲解。

### 接口

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/ask?question=...` | 兼容旧调用，纯 FAQ 检索 |
| POST | `/api/ask` | body：`question`、`ai`、`history`，支持多轮上下文与可选模型 |
| POST | `/api/feedback` | body：`question`、`answer`、`matched_question`、`helpful`、`comment` |
| GET | `/api/config` | 返回模型是否可用、provider/model，不返回 Key |
| GET | `/api/metrics` | 返回效果评估页数据，并附带用户反馈汇总 |
| GET | `/api/kb` | 返回知识库浏览数据：主题分组、375 条 FAQ 与别名 |
| GET | `/api/feedback/stats?limit=20` | 返回反馈汇总与最近 N 条反馈记录 |
| POST | `/api/ask/stream` | 真实 SSE 流式回答，事件依次为 `status/meta/delta/done` |
| GET | `/admin` | 本地数据管理页：CSV 上传、待审核、通过/拒绝 |
| POST | `/api/admin/import` | body：`csv_text`；解析并写入待审核区 |
| GET | `/api/admin/pending` | 返回待审核记录 |
| POST | `/api/admin/review` | body：`id`、`action=approve/reject` |
| GET | `/api/admin/audit` | 返回最近管理操作审计（需管理令牌时带 `X-Admin-Token`） |
| GET | `/manifest.webmanifest` | PWA 清单 |
| GET | `/sw.js` | Service Worker |
| GET | `/icons/{name}` | PWA 图标（192/512/180） |

反馈默认写入 `data/feedback.jsonl`，可用环境变量 `FAQ_FEEDBACK_PATH` 指向其他位置；该文件不进入 Git。

旧地址兼容：`/topics` 会 307 跳转到 `/#/kb`，`/ask?question=` 会跳转到 `/?q=` 并自动发起提问。

后台导入先写入 `data/pending_faqs.json`，审核通过才追加到 FAQ CSV 并重建检索索引；可设置 `FAQ_ADMIN_TOKEN`，并在请求头携带 `X-Admin-Token`。默认是本地课程演示，不开启鉴权；公网部署前必须加鉴权。

管理操作会追加到 `data/admin_audit.jsonl`（导入、审核、未授权访问；不记录 Token），`/admin` 页面底部可直接查看最近记录。该文件与待审核、反馈文件一样不进入 Git 和提交包。

### 护栏

`src/guardrails.py` 在检索前拦截空问题、超长问题、手机号/身份证、提示注入和明显超范围请求。被拦截时返回 `blocked=true` 与可读提示，不访问知识库或模型。

## 5. 当前技术路线

### 轻量版最终方案

- 使用 CSV 文件维护FAQ知识库
- 将标准问题与扩展问法统一纳入索引
- 先做停用词过滤，再使用字符级分词与 IDF 加权构建简易文本向量
- 使用余弦相似度排序，并按 FAQ 去重返回 Top-K 候选
- 加入基础拒答阈值
- 使用 FastAPI + HTML/CSS/JavaScript 提供 App 式多视图交互界面
- 提供 6 个主题分类、120 个快捷问题和对话式答案展示
- 支持最近 3 轮会话上下文、查询归一化、SSE 流式输出与停止生成
- 回答支持“有帮助/没帮助”反馈，反馈统计页展示满意率
- 检索前做隐私、提示注入和超范围轻量护栏
- 提供 `/admin` 本地数据管理：CSV 导入、去重、待审核、通过/拒绝
- 内置“知识库”页与“效果评估”页，可浏览 375 条 FAQ，并查看留一法指标、方案对比曲线、标准/别名对比和置信度分桶

### 当前已验证内容

- FAQ知识库已扩展到95条标准FAQ
- 评估脚本已成功输出统计信息：375 条 FAQ、1497 个展开检索样本、1122 个别名问法
- 命令行Demo已成功启动并退出
- 检索器已成功完成多次真实问答匹配
- 多视图玻璃拟态 Web Demo 已启动并验证可访问，支持视图切换、知识库浏览、主题切换、快捷问题、聊天式问答、独立 Top-3 候选解释、效果评估与反馈统计
- 60个主题快捷问题均能在知识库中找到对应标准 FAQ，无低于 0.45 阈值的悬空问题

### 检索效果（留一法）

评估时排除当前查询本身，避免“标准问法/别名直接命中自己”造成虚高；候选按 FAQ 去重。

| 指标 | 全部样本 | 标准问法 | 别名问法 |
| --- | ---: | ---: | ---: |
| 样本数 | 1497 | 375 | 1122 |
| Top-1 准确率 | 64.60% | 85.07% | 57.75% |
| Top-3 准确率 | 85.30% | 97.60% | 81.19% |
| MRR | 0.7417 | 0.9098 | 0.6855 |

### 本地训练模型与数据划分

`train.py` 用 scikit-learn 在本机训练一个轻量意图分类模型（无需联网、无需 GPU），并把 375 个 FAQ 的 1497 条问答样本做可复现的训练/验证/测试划分：

| 项目 | 数值 |
| --- | ---: |
| 标准问题 / 问法样本 | 375 / 1122 |
| 展开样本 | 1497 |
| 训练集 / 验证集 / 测试集 | 747 / 375 / 375 |
| 测试集 FAQ 覆盖 | 375 / 375 |
| FAQ 分类 Top-1 / Top-3（测试集） | 49.33% / 70.93% |
| 主题分类准确率（测试集） | 88.80% |
| 测试集重排 Top-1（α=0.5，排除自命中） | 56.00% → 59.47% |

- 特征：字符 1–3 gram TF-IDF，只用训练集拟合，验证/测试集只 transform，避免信息泄漏。
- 划分：按 FAQ 分层、固定随机种子；每个 FAQ 至少 1 条进训练集，测试集每个 FAQ 1 条且优先取“问法样本”，用来检验对改写问法的泛化。
- 训练产物：`data/splits/{train,val,test}.jsonl`、`data/models/faq_clf.joblib`、`data/models/metrics.json`。
- 优化目标在验证集上选：正则化强度 C 与重排融合系数 α；测试集只做最终报告，不参与调参。
- 线上用法：Web Demo 顶部“模型重排”按钮（默认关闭，可在“独立展示”里看到 Top-3 候选变化）；`/api/ask` 支持 `rerank` 参数，`/api/ml/info` 返回模型就绪状态与指标。

```bash
py -3 -m pip install -r requirements-ml.txt   # 可选：scikit-learn + torch + transformers
py -3 train.py                                # 生成划分 + 训练 + 评估
py -3 scripts/train_siamese.py                # 可选：CPU 训练孪生网络句向量
py -3 scripts/download_sbert.py               # 可选：下载 BGE small zh 句向量模型
py -3 train.py --seed 42                      # 指定划分随机种子
```

### 语义检索（可选）

字面 TF-IDF 对“同义不同词”不敏感，因此增加两条语义通道，与字面分数加权混合（默认语义权重 0.7）：

- **自训孪生网络**：字符级 BiLSTM + Attention 双塔，InfoNCE 对比损失，CPU 可训练，产物 `data/models/siamese.pt`。
- **预训练句向量**：BGE-small-zh（sentence-BERT 类中文模型），CPU 推理，产物目录 `data/models/bge-small-zh`。

```bash
python scripts/demo_requirements.py  # 一次性演示：字面 vs 句向量检索、三个孪生模型的余弦相似度、保险语料检索
py -3 scripts/train_siamese.py     # 自训孪生网络（约 1 分钟，CPU）
py -3 scripts/download_sbert.py    # 下载 BGE 模型（约 100 MB，走 hf-mirror）
py -3 scripts/eval_semantic.py     # 对比三种方案的 Top-1
```

```bash
FAQ_SEMANTIC_WEIGHT=0.7            # 语义权重，0 = 纯字面
FAQ_SEMANTIC_BACKEND=siamese|sbert # 强制使用某条通道
FAQ_SEMANTIC_DISABLE=1             # 完全关闭语义检索
```

测试集 Top-1（375 条 FAQ）：TF-IDF 0.6507，自训孪生网络 0.6400（用 1122 条训练问法重训，索引为 375 条标准问法），BGE 0.7520，混合（BGE 0.7）0.7307。孪生网络受训练问法规模限制，仅作可复现的对照实现；生产默认走 BGE + 字面混合。界面中候选卡会显示“字面 x.xx · 语义 x.xx”，侧栏显示当前检索通道。

**指定数据集实验（课程要求）**：报告 §14 给出了与项目要求逐条的对照。三个公开数据集的用法如下：

```bash
python scripts/prepare_qqp.py          # Quora Question Pairs：363,846 训练对 / 40,430 验证对
python scripts/train_siamese_qqp.py --max-pairs 200000 --epochs 12 --batch-size 512 --lr 5e-4 --name siamese_qqp_full
python scripts/prepare_lcqmc.py        # LCQMC 中文问句相似度：238,766 训练对 / 8,802 验证对
python scripts/train_siamese_qqp.py --data-dir data/external/lcqmc --mode char --max-pairs 60000 --epochs 6 --name siamese_lcqmc --dev-split validation
python scripts/prepare_insurance_qa.py # 中文保险 QA（Ddream-ai/InsuranceCorpus，3,788 条咨询-回复）
```

| 数据集 | 规模 | 模型 | 评测 |
| --- | --- | --- | --- |
| Quora Question Pairs (QQP) | 363,846 训练对 | 英文词级 BiLSTM + Attention 孪生网络 | dev 同义判定 0.6487、AUC 0.6637，800 候选 Top-1 0.1263（英文小模型，仅作对照） |
| LCQMC（中文问句相似度） | 238,766 训练对 | 中文字符级 BiLSTM + Attention 孪生网络 | dev 同义判定 0.6838、AUC 0.7627，800 候选 Top-1 0.8912 |
| 中文保险行业 QA | 公开版 3,788 条（2 万对版本需授权语料） | 作为领域知识库，用 BGE 句向量检索 | 报告 §14 说明 |

`data/external/` 不随仓库提交；中文保险 QA 的 2 万对版本在可访问镜像上没有稳定来源，公开可得版本已接入为知识库语料，换更大的 `{"q1","q2","label"}` JSONL 后可直接复用同一训练脚本。

### 效果评估页

点击顶部导航“效果评估”，或直接访问 `http://127.0.0.1:7860/?metrics=1`，可打开效果评估页。页面数据由 `tools/build_eval_dashboard.py` 生成 `data/eval_dashboard.json`，前端读取后绘制：

- 字符计数、字符+IDF（当前方案）、字符+双字 IDF、字符+BM25 四种方案的 Top-1/Top-3 曲线（0–100% 全量轴）
- 本地模型曲线面板：正则强度 C 扫描、训练样本数学习曲线、重排融合系数 α 扫描（验证集留出，测试集不参与）
- 标准问法 vs 别名问法的 Top-1/Top-3/MRR 对比
- 高/中/低置信度分桶命中率
- 每种方案的指标明细

![效果评估页](docs/eval-preview.png)

> 说明：本页同时展示轻量检索的离线留一法指标曲线，以及本地训练模型的曲线面板（正则强度 C 扫描、学习曲线、重排融合系数 α 扫描）；本地模型的精度与数据划分见下方“本地训练模型与数据划分”。

### 本地模型训练平台

左侧“模型训练”分 5 步，对应视频中的完整流程，数据与模型都由本机 Python 计算（无 GPU、无外网依赖）：

| 页面 | 能力 |
| --- | --- |
| 数据管理 | 375 条标准 FAQ 展开成 1497 条样本；主题分布、样本预览；滑杆调节比例（默认 70/15/15，当前入库划分 747/375/375），Batch Size 可选，点“执行划分”写出 `data/splits/*.jsonl`；固定种子 42 可复现 |
| 模型配置 | TF-IDF + LR（扫正则强度 C）、TF-IDF + RandomForest（树数 100/200/400）、TF-IDF + KNN（k=3/5/9）三种本地模型；展示当前模型的向量器与分类器结构摘要 |
| 训练管理 | 5 阶段步骤条（准备数据 → TF-IDF 向量化 → 参数扫描 → 主题分类器 → 保存并热加载），每阶段实时显示状态与明细；进度条、耗时计时、带时间戳的日志、训练/验证损失与准确率曲线实时刷新；“开始/停止训练”；完成后给出验证 Top-1、验证损失、主题准确率、模型大小与总耗时 |
| 模型管理 | 保存当前模型为 joblib（`data/models/index.json` 注册表）、加载历史模型并热替换问答重排器、下载、删除；可选 ONNX 导出（需安装 skl2onnx） |
| 推理预测 | 输入问题 → 预测主题类别、Top-1 置信度与 Top-3 FAQ（含概率条），用于观察模型本身的行为 |

接口：`GET /api/train/state`、`POST /api/train/dataset`、`GET /api/train/options`、`POST /api/train/config`、`POST /api/train/start`、`POST /api/train/stop`、`GET /api/train/models`、`POST /api/train/models/save|load|delete`、`GET /api/train/models/download`、`POST /api/train/onnx`、`POST /api/train/predict`。

【注意】训练页会把训练产物写入 `data/models/`（默认 `faq_clf.joblib`），与 `train.py` 生成的正式重排模型同目录；课堂演示时如果希望保留正式指标，演示后重新执行 `py -3 train.py` 即可恢复（本仓库提交的模型即 `train.py` 产物，1585.3 KB，测试集 Top-1 49.33% / Top-3 70.93%）。

### 可选接入大模型（默认关闭）

项目不依赖大模型也能完整运行。配置 API Key 后，页面顶部“AI 增强”按钮会变为可点击状态：先由 FAQ 检索确定事实答案，再让模型基于该答案和 Top-3 候选项做中文润色；模型失败或超时会自动回退到原始检索答案。

最简方式（推荐，Key 不需要发到聊天里）：

```powershell
.\configure_ai.ps1
```

脚本会隐藏输入 Key，写入本地 `.env`，停止旧的 Web Demo 并重新启动页面。`.env` 已被 `.gitignore` 忽略，不会提交到 GitHub。

也可以手动设置环境变量：

```powershell
$env:DEEPSEEK_API_KEY="sk-..."
$env:DEEPSEEK_MODEL="deepseek-chat"
$env:DEEPSEEK_BASE_URL="https://api.deepseek.com"
py -3 web_demo.py
```

也可以使用任意 OpenAI 兼容接口：

```powershell
$env:LLM_API_KEY="..."
$env:LLM_BASE_URL="https://your-endpoint/v1"
$env:LLM_MODEL="your-model"
py -3 web_demo.py
```

说明：

- `web_demo.py` 会自动读取本地 `.env`；`.env.example` 仅提供字段示例，真正的 `.env` 不会提交。
- 未配置 Key 时按钮显示为灰色未启用状态，点击会提示配置方式；页面仍按纯检索方式工作。
- 只有检索分数达到 0.45 才会调用模型；低置信度问题继续走拒答逻辑。
- Key 只通过环境变量读取，不写入代码、CSV、Git 仓库或提交包。
- 模型只接收问题、检索答案和 Top-3 候选文本，不接收整份知识库。
- 接口超时默认 8 秒，失败时保留原答案并提示已回退。

### P2：部署与工程化

混合检索、Docker/PWA、管理审计和 License 的评估与取舍见 [docs/p2-evaluation.md](docs/p2-evaluation.md)。

- 混合检索对比：字符 + IDF 当前 Top-1 81.17%；双字 IDF 81.43%、BM25 81.17%，提升不足 1 条样本，暂不替换生产检索器（该对照实验基于 95 条 FAQ 旧基准；2026-12-12 扩库到 375 条后当前 Top-1 为 64.60%，四方案未重跑）。
- Docker：`Dockerfile` + `docker-compose.yml`，容器内监听 `0.0.0.0:7860`，带健康检查。
- PWA：manifest、Service Worker、192/512/180 图标；可安装为独立窗口。
- 审计：`data/admin_audit.jsonl` 记录导入/审核/未授权访问，不记录 Token。
- License：MIT。

### 后续增强方向

- 当 FAQ 超过 500 条或别名 Top-1 成为瓶颈时，再切换双字/混合检索并用同一留一法复测
- 对比轻量方法与深度学习方法
- 进一步补充错误案例分析和答辩演示流程
- 后续再升级为 Sentence-BERT 版本

## 6. 小组分工建议

### 4人组

1. **数据负责人**：整理FAQ知识库、扩展问法、划分测试集
2. **算法负责人**：完成检索逻辑、参数调优、实验分析
3. **系统负责人**：实现Web Demo、前端交互与接口联调
4. **文档与答辩负责人**：撰写项目报告、整理PPT与演示视频、负责答辩汇报

## 7. 4周实施计划

### 第1周
- 明确应用场景（如教务FAQ）
- 完成知识库初版整理
- 跑通基础检索流程

### 第2周
- 扩充FAQ条目
- 增加测试样本
- 完成基础实验记录

### 第3周
- 增加Top-K、阈值控制与错误分析
- 优化交互界面
- 补充对比实验

### 第4周
- 完成项目报告与PPT
- 整理代码、实验截图、演示流程
- 准备答辩

## 8. 可作为创新点的内容

- 同义问扩展机制
- 低置信度拒答策略
- Top-K候选推荐
- 轻量方法与深度学习方法对比
- 面向真实校园场景的FAQ系统设计

## 9. 当前状态

目前已完成轻量版骨架、375 条 FAQ 知识库、1497 个检索样本、评估脚本与效果评估页、多视图玻璃拟态 FastAPI Web Demo、6 类主题与 120 个快捷问题，以及报告/PPT/提交材料。

P0（会话记忆、查询归一化、反馈闭环）、P1（SSE 流式/停止、CSV 导入与审核、轻量护栏）与 P2（混合检索对比、Docker/PWA、管理审计、MIT License）已实现；本地训练模型、可复现数据划分与训练平台（数据管理 / 模型配置 / 训练管理 / 模型管理 / 推理预测）已落地，语义检索（自训孪生网络 + BGE 句向量混合，测试集 Top-1：BGE 0.7520、字面 0.6507、孪生网络 0.6400、混合 0.7307；并接入 QQP / LCQMC 指定数据集对照实验），71 项单元测试通过（训练平台训练完成后自动热加载新模型；公网侧补齐管理令牌强制校验、GZip、`/api/health` 与按 IP 限流，并接入 GitHub Actions CI；无 scikit-learn 时自动跳过 5 项模型与 2 项训练推理用例）。混合检索目前只做离线对比，线上仍默认字符 + IDF，效果评估页中的 BM25 指标不代表生产默认启用；Docker 配置已提供，但当前电脑未安装 Docker，未执行镜像构建。
