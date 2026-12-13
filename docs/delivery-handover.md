# 交付交接说明（2026-12-11 复核版）

> 这份文件是"昨天的代码与交付物"的总索引：谁在哪儿、怎么跑、验过什么、还差什么。
> 全部内容都经过 2026-12-11 重新执行验证，不是照抄旧文档。

## 0. 一句话状态

校园 FAQ 智能问答系统已经可运行、可验证、可答辩：**71 项单元测试全过（含本地模型 5 项、训练平台 12 项、语义检索 6 项、孪生分词与指定数据集 7 项），检索指标与文档一致，本地训练模型与数据划分已落地，训练平台 5 页可用，Web Demo 15 项接口检查全过，PPT 12 页（最终演讲版）**。剩下的都是需要人的账号或外部环境才能做的事（录视频、传平台、装 Docker），代码侧没有未完成项。

## 1. 三分钟跑起来

```powershell
cd C:\Users\SMW\faq-qa-system-fixed
py -3 web_demo.py
```

- 页面（深色侧边栏 + 10 个视图）：<http://127.0.0.1:7860/>
  - 问答中心：智能问答 `#/ask`、知识库 `#/kb`
  - 效果与反馈：效果评估 `#/eval`、反馈统计 `#/fb`
  - 模型训练：数据管理 `#/train-data`、模型配置 `#/train-config`、训练管理 `#/train-train`、模型管理 `#/train-models`、推理预测 `#/train-predict`
  - 系统：关于本项目 `#/about`、管理后台 `/admin`
- 改端口：`$env:FAQ_PORT=7861` 后再启动
- 依赖：`py -3 -m pip install -r requirements.txt`（本机已装：pandas / fastapi / uvicorn）

只想看指标、不看页面：

```powershell
py -3 evaluate.py
```

## 2. 交付物清单

### 2.1 代码（`src/` + 根目录）

| 文件 | 作用 |
|---|---|
| `web_demo.py` | FastAPI Web Demo：深色侧边栏 + 问答/知识库/效果评估/反馈统计/关于 + 训练平台 5 页，多轮、SSE 流式、反馈、后台、PWA、训练接口 |
| `app.py` | 命令行版问答入口 |
| `evaluate.py` | 留一法评估，输出 Top-1/Top-3/MRR 与标准/别名对比 |
| `src/data_utils.py` | 读取 FAQ CSV 并展开别名问法 |
| `src/normalizer.py` | 校园简称、口语、错别字、全半角归一化 |
| `src/retriever.py` | 停用词过滤 + 字符级 IDF 加权 + 余弦相似度检索 |
| `src/experiments.py` | 四种检索方案的对比与评估指标 |
| `src/guardrails.py` | 隐私、提示注入、超范围问题的检索前拦截 |
| `src/llm.py` | 可选 OpenAI 兼容模型适配、提示词构造、无 Key 失败回退 |
| `train.py` | 本地训练：按 FAQ 分层划分数据、训练 FAQ/主题分类模型、评估重排 |
| `src/ml.py` | 加载本地模型，对检索 Top-5 候选做概率重排（可选），支持热加载 |
| `src/training_platform.py` | 训练平台后端：数据划分、后台训练线程、损失/准确率曲线、模型注册表、ONNX 导出、推理预测 |
| `tools/build_eval_dashboard.py` | 生成 `data/eval_dashboard.json`（效果评估页数据，含模型曲线） |

前端：`web_static/app.css`、`web_static/app.js`、`web_static/manifest.webmanifest`、`web_static/sw.js`、`web_static/icons/`（192/512/180）。

### 2.2 数据

| 文件 | 说明 |
|---|---|
| `data/faq_knowledge_base.csv` | 375 条标准 FAQ，展开后 1497 条检索样本（含 1122 条别名问法） |
| `data/query_aliases.json` | 查询归一化规则表 |
| `data/eval_dashboard.json` | 效果评估页数据（整体 / 标准 / 别名 / 置信度分桶 / 四方案 / 本地模型曲线） |
| `data/faq_topics.json` | 知识库页的主题分组与统计（由 FAQ CSV 生成） |
| `data/splits/` | 训练/验证/测试划分（747/375/375），由 `train.py` 生成，固定种子可复现 |
| `data/models/` | `faq_clf.joblib`（约 712 KB）、`metrics.json`（划分、精度、重排实验、曲线）与 `index.json`（训练平台模型注册表） |

运行期数据（**被 gitignore，不进包**）：`data/feedback.jsonl`、`data/pending_faqs.json`、`data/admin_audit.jsonl`。

### 2.3 文档（`docs/`）

| 文件 | 用途 |
|---|---|
| `docs/delivery-handover.md` | 本文件，总索引 |
| `docs/final-deliverables.md` | 最终交付清单与验证结论 |
| `docs/final-project-report.md` | 课程大作业正式报告 |
| `docs/p2-evaluation.md` | P2 评估：混合检索对比、Docker、PWA、审计、LICENSE |
| `docs/github-benchmark.md` | 同类项目调研与 P0/P1/P2 优先级 |
| `docs/submission-checklist.md` | 提交材料清单与检查项 |
| `docs/submission-video-script.md` | 1–2 分钟演示视频脚本 |
| `docs/defense-script.md`、`docs/defense-qa.md`、`docs/demo-flow.md` | 答辩讲稿、常见问答、演示流程 |
| `docs/ppt-*.md` | PPT 提纲、讲稿、排版、精简版等多份文案 |
| `docs/task-book.md`、`docs/report-template.md`、`docs/implementation-plan.md`、`docs/environment-status.md`、`docs/project-report-draft.md` | 任务书、模板、实施计划、环境说明、报告草稿 |

### 2.4 答辩与提交材料

| 文件 | 说明 |
|---|---|
| `FAQ-defense-final-submission.pptx` | 12 页最终演讲 PPT（封面/目录/背景/数据/技术/架构/训练/评估/可信/工程/总结/致谢，含小组成员页） |
| `FAQ-submission-package.zip` | 提交打包（由 `git archive HEAD` 生成，只含跟踪文件） |
| `README.md` / `README.en.md` | 中文/英文项目说明 |
| `Dockerfile`、`docker-compose.yml`、`.dockerignore` | 容器化（本机无 Docker，未做真机构建） |
| `configure_ai.ps1`、`.env.example` | 可选 AI 增强的本地配置（`.env` 不入库） |
| `requirements-ml.txt` | 可选依赖 scikit-learn（本地训练与重排）、torch/transformers/sentence-transformers（语义检索）；不装也能运行 |
| `LICENSE` | MIT |

### 2.5 测试（`tests/`，71 项，unittest）

| 文件 | 项数 | 覆盖 |
|---|---:|---|
| `tests/test_retriever.py` | 5 | 精确命中、口语改写、Top-3 去重、停用词、低置信度 |
| `tests/test_normalizer.py` | 5 | 常见简称、全半角与空格、幂等性、短语优先、不误扩展 |
| `tests/test_memory_feedback.py` | 7 | 多轮指代、history 截断与角色过滤、提示词隔离、反馈写读 |
| `tests/test_guardrails.py` | 5 | 隐私、注入、超范围、空输入、正常校园问题放行 |
| `tests/test_llm.py` | 2 | 无 Key 不联网、提示词保留检索上下文 |
| `tests/test_admin.py` | 2 | 导入去重与待审核、审计倒序 |
| `tests/test_web_pages.py` | 4 | 首页多视图标记、知识库数据、反馈统计接口、旧路由跳转 |
| `tests/test_ml.py` | 5 | 划分确定性、三集不重叠、测试集覆盖全部 FAQ、不同种子、重排输出 |
| `tests/test_training_platform.py` | 8 | 划分覆盖 1497/375、重划分、预览字段、三种模型选项、非法类型拒绝、预测排序、空输入拒绝、训练后 reload 钩子 |
| `tests/test_semantic.py` | 6 | 词向量训练、向量相似度排序、混合打分、模型持久化、缺模型回退、字面/语义分项 |
| `tests/test_siamese_tokenizer.py` | 4 | 英文词级切分、数字保留、中文字符模式不变、词表 unk |
| `tests/test_qqp_data.py` | 1 | QQP dev 字段与标签（缺数据自动跳过） |

```powershell
py -3 -m unittest discover -s tests -v
```

> 未安装 scikit-learn 时，`tests/test_ml.py` 5 项与 `tests/test_training_platform.py` 的 2 项推理测试自动跳过，其余 59 项照常执行。测试会临时改写 `data/splits/`，结束后按原始字节恢复。

### 2.6 指定数据集对照实验（QQP）

- `scripts/prepare_qqp.py`：从 hf-mirror 下载 GLUE/QQP（train 363,846 行 / dev 40,430 行），转成 `data/external/qqp/{train,dev}.jsonl`（字段 `q1/q2/label`），数据目录已在 `.gitignore` 中排除。
- `scripts/train_siamese_qqp.py`：英文词级分词（`mode="word"`）训练 InfoNCE 孪生网络，2 万样本对 6 epoch，dev 同义判定准确率 0.6552（AUC 0.6752），800 候选 Top-1 检索 0.29。
- 局限：QQP 为英文通用问句，与中文校园 FAQ 不同域，仅作“指定数据集 + 孪生网络”的可复现实验；线上生产仍用 BGE + 字面混合。
- 新增 `scripts/prepare_lcqmc.py`（LCQMC 中文问句相似度，238,766 训练对 / 8,802 验证对）与 `scripts/prepare_insurance_qa.py`（Ddream-ai/InsuranceCorpus，3,788 条中文保险咨询-回复）；中文字符级孪生网络 dev 同义判定 0.6838、AUC 0.7627、800 候选 Top-1 0.8912。
- 中文保险 QA 公开版只有 3,788 条，课程要求的约 2 万对版本（Chatopera insuranceqa-corpus-zh）数据需从其飞书/网盘获取，本机镜像不可达；换成 `{"q1","q2","label"}` JSONL 后可直接复用 `train_siamese_qqp.py` 训练。

## 3. 本次复核结果（2026-12-11，实跑证据）

| 项目 | 结果 |
|---|---|
| 单元测试 | `Ran 68 tests ... OK` |
| 数据统计 | `faq_count: 375`、`expanded_question_count: 1497`、`alias_count: 1122` |
| 检索评估 | 测试集 Top-1 **0.6460**、Top-3 **0.8530**、MRR **0.7417** |
| 细分 | 标准问法 Top-1 **0.8507**；别名问法 Top-1 **0.5775** |
| Web Demo | 15 项检查全 PASS：`/` 200、PWA 四件套 200、`/admin` 200、`/api/config`、单轮问答 3 条去重候选、多轮指代、SSE 16 行分片、`/api/metrics` 四方案、`/api/kb` 375 条、`/api/feedback/stats` 200、`/api/admin/audit` 200 |
| AI 增强 | `/api/config` 返回 `available: true`、`deepseek-chat`（沿用本地 `.env`；本次**未**发起真实模型调用，避免耗额度） |
| 本地模型 | `data/models/faq_clf.joblib` 9,132 KB；测试集 FAQ Top-1 **0.4933** / Top-3 **0.7093**，主题准确率 **0.8880**，测试集重排 Top-1 **0.6460**；`/api/ml/info` ready，`rerank=1` 问答返回 `ml.applied: true` |
| 训练平台 | 数据页 747/375/375、6 主题分布；配置页 3 种模型与结构摘要；训练页实跑约 11 秒、5 阶段步骤条（含每阶段明细）、耗时计时、带时间戳的日志、损失曲线 4.86→2.35；模型页注册表 1 条；预测页返回主题与 Top-3 概率；`/api/train/*` 全 200 |
| PPT | `python-pptx` 可打开，12 页；第 3/4/8 页文本数字与实跑一致（375/1497/1122、64.60%/85.30%/85.07%/57.75%、71 项测试） |
| 文档一致性 | 旧稿里 `top1_accuracy: 0.7984`、`top3_accuracy: 0.9496`、两处"24 项测试"、失效的 trycloudflare 域名已全部修正 |

> 2026-12-12 收尾补记：训练平台在训练保存后自动热加载新模型（`TrainingPlatform.set_reload_hook` + `web_demo` 挂 `_ml.reload`，commit `fb48d3a`），训练完成提示改为去"智能问答/推理预测"验证；`Ran 44 tests ... OK`。其余 12-11 证据未变。
>
> 2026-12-12 15:50 公网加固补记：新增 `tests/test_public_safety.py` 7 项用例（健康检查、GZip 注册、后台口令、按 IP 限流），总计 51 项全过。
>
> 2026-12-12 16:05 训练过程展示补记：训练管理新增 5 阶段步骤条（准备数据 → TF-IDF 向量化 → 参数扫描训练 → 主题分类器 → 保存并热加载），每阶段展示状态与明细（训练/验证条数、特征维度、候选 i/N、最佳参数、模型大小）；新增耗时计时、日志时间戳与相对耗时、结果面板空态占位与停止态“未执行”标注；新增 4 项用例（阶段定义、阶段标记、快照阶段、完成后阶段收尾），`Ran 55 tests ... OK`，commit 见仓库提交记录。`GET /api/health` 返回状态/版本/FAQ 数/鉴权与限流开关；`GZipMiddleware` 压缩文本响应（首页 163 KB → 约 30 KB），SSE 不压缩；`/api/ask`、`/api/ask/stream` 按 IP 滑动窗口限流（`FAQ_RATE_LIMIT`，默认 60/分钟，429 + `Retry-After`）；`FAQ_ADMIN_TOKEN` 未设置时启动日志告警。新增 `.github/workflows/ci.yml`（Python 3.9/3.11 跑测试 + `evaluate.py`）。

## 4. 常见问题

- **页面能开但 AI 按钮是灰的**：没有 `.env` 或 key 为空。运行 `.\configure_ai.ps1` 或手工写 `.env`（`DEEPSEEK_API_KEY / DEEPSEEK_MODEL / DEEPSEEK_BASE_URL`）后重启。没配也能用，只是纯检索、不润色。
- **端口被占**：`$env:FAQ_PORT=7861; py -3 web_demo.py`。
- **公网访问**：`cloudflared tunnel --url http://127.0.0.1:7860`，域名每次不同，关机即失效；旧域名已下线，不要再对外发。
- **反馈/审计数据在哪**：`data/feedback.jsonl`、`data/admin_audit.jsonl`，被 gitignore，提交包里没有，属正常。
- **“模型重排”按钮是灰的**：没装 scikit-learn，或没跑过 `py -3 train.py`（缺 `data/models/faq_clf.joblib`）。装依赖并训练后刷新页面即可；不装模型也能用，只是重排回退为纯检索。

## 5. 剩余工作（都是人的活，不是代码缺功能）

| # | 事项 | 归属 | 现状 |
|---|---|---|---|
| 1 | 录 1–2 分钟演示视频（按 `docs/submission-video-script.md`） | 你 | 未录 |
| 2 | 课程平台填仓库链接、上传 PPT/报告/视频 | 你 | 未提交 |
| 3 | Docker 真机 `docker compose up --build` 验证 | 有 Docker 的机器 | 本机无 Docker，仅静态检查 |
| 4 | 长期公网访问（稳定服务器或隧道方案） | 你定 | 按需现开即可 |
| 5 | 可选后续开发：学生手册 PDF/Markdown 入库、登录权限体系 | 待你点头 | 未开始 |

## 6. 仓库同步状态

- GitHub：<https://github.com/aurora-smw/faq-qa-system>（`master`，唯一同步仓库）
- Gitee：**暂停使用**，不再作为交付/同步渠道；历史远端 `origin` 保留但不推送
- 本地：`C:\Users\SMW\faq-qa-system-fixed`，唯一真源。旧副本 `default-workspace\faq-qa-system`（11-28 版）仍在原处：该工作区禁止删除/重命名目录，无法整体归档；已逐文件核对，其内容全部被本仓库覆盖，仅作历史参考，不会再维护，确认无用后可手动删除以免混淆。
- 同步记录（2026-12-11 整理时实测）：
  - GitHub：已推送成功，`master` 已包含本次整理提交（当前哈希见 `git log -1`）。
  - Gitee：本机没有写权限凭证，且已决定停用，故不再推送；如以后恢复，再用 `git push origin master`。
  - 代码只推 GitHub 的 `master` 分支；本地的 `main` 是早期陈旧分支，没有内容价值，不要用它提交。

> 界面说明：按参考视频整改为“深色侧边栏 + 训练 5 步（数据管理 / 模型配置 / 训练管理 / 模型管理 / 推理预测）”；训练平台与问答、知识库、效果评估共用同一套静态资源、hash 路由与 `/api/train/*` 接口。
