# FAQ项目最终交付清单

## 一、项目代码

- `app.py`：命令行 FAQ 问答程序
- `web_demo.py`：App式 FastAPI Web Demo
- `evaluate.py`：FAQ 数据统计与留一法准确率评估
- `src/data_utils.py`：FAQ 数据加载与别名扩展
- `src/normalizer.py`：校园简称、口语、错别字与全半角归一化
- `src/retriever.py`：停用词过滤 + 字符级 IDF 加权检索器
- `src/experiments.py`：检索方案对比与评估指标
- `src/llm.py`：可选 OpenAI 兼容模型适配、提示词构造与失败回退
- `tools/build_eval_dashboard.py`：生成 `data/eval_dashboard.json`
- `data/faq_knowledge_base.csv`：校园教务 FAQ 知识库
- `data/query_aliases.json`：查询归一化规则
- `data/eval_dashboard.json`：页面“效果评估”页数据
- `web_static/app.css`、`web_static/app.js`：Web Demo 前端资源
- `web_static/manifest.webmanifest`、`web_static/sw.js`、`web_static/icons/`：PWA 清单、Service Worker 与图标
- `Dockerfile`、`docker-compose.yml`、`.dockerignore`：容器化运行
- `LICENSE`：MIT License
- `.env.example`：可选模型配置示例（不含真实 Key）
- `tests/test_retriever.py`：检索器单元测试（精确命中、改写、Top-3 去重、停用词、低置信度）
- `tests/test_normalizer.py`：归一化与别名规则测试
- `tests/test_memory_feedback.py`：多轮指代、提示词隔离与反馈读写测试
- `tests/test_guardrails.py`：隐私、注入、超范围与天气类拦截
- `tests/test_admin.py`：后台导入去重与操作审计
- `tests/test_llm.py`：模型适配、提示词上下文与无 Key 回退测试
- `tests/test_ml.py`：数据划分确定性与重排测试（无 scikit-learn 时自动跳过）
- `tests/test_semantic.py`：语义混合打分、按 FAQ 聚合、权重与降级测试
- `train.py`、`src/ml.py`：本地训练脚本与模型重排模块
- `data/models/faq_clf.joblib`、`data/models/metrics.json`、`data/splits/`：模型与数据划分产物
- `requirements-ml.txt`：可选训练依赖（scikit-learn / torch / transformers）

## 二、项目文档

- `README.md`：项目说明与运行方式
- `docs/task-book.md`：项目任务书
- `docs/report-template.md`：报告模板
- `docs/implementation-plan.md`：实施计划
- `docs/environment-status.md`：环境状态说明
- `docs/project-report-draft.md`：报告草稿
- `docs/final-project-report.md`：课程大作业正式报告

## 三、答辩材料

- `FAQ-defense-final-submission.pptx`：12页最终演讲PPT（目录 + 致谢 + 小组成员页）
- `docs/ppt-outline.md`：PPT 提纲
- `docs/ppt-full-script.md`：正式答辩 PPT 讲稿版
- `docs/ppt-short-slides.md`：精简上屏版
- `docs/ppt-layout-guide.md`：逐页排版建议
- `docs/ppt-fast-10-slides.md`：历史文档，10 页答辩速讲版（已被 12 页最终版取代）
- `docs/ppt-final-style-10-slides.md`：历史文档，10 页成品风格文案（已被 12 页最终版取代）
- `docs/defense-script.md`：答辩讲稿
- `docs/demo-flow.md`：演示流程
- `docs/defense-qa.md`：常见答辩问题与回答
- `docs/submission-video-script.md`：1–2分钟演示视频脚本
- `docs/submission-checklist.md`：提交前检查清单

## 四、PPT 文件

正式答辩 PPT 已生成在项目根目录：

```text
FAQ-defense-final-submission.pptx
```

- 共 12 页
- 已用 `python-pptx` 重新打开检查
- 第 1、3、4、5、6、8、9、10 页已通过 `office_render` 视觉检查
- 第 8 页已加入留一法 Top-1 / Top-3 准确率与“效果评估”页截图

## 五、验证结果

已确认：

- FAQ 知识库共 375 条标准 FAQ
- 展开后共 1497 条检索问题样本
- 其中包含 1122 条别名问法
- 留一法评估：Top-1 64.60%，Top-3 85.30%，MRR 0.7417
- 标准问法 Top-1 85.07%，别名问法 Top-1 57.75%
- 首页访问 HTTP 200
- API 返回 `OK=True`，候选数为 3，候选按 FAQ 去重
- `/api/metrics` 返回四种方案、置信度分桶和标准/别名对比
- App式 Web Demo 已启动并完成桌面端、移动端截图验证
- 页面内置“智能问答 / 知识库 / 效果评估 / 反馈统计 / 关于”五个界面，桌面端与移动端均无横向溢出
- 页面顶部提供“AI 增强”开关：未配置 Key 时显示为灰色未启用，点击会提示配置方式；配置后才会调用模型，失败自动回退
- DeepSeek Key 已通过本地 `.env` 配置，真实调用验证：`ai_used=True`、`answer_origin=model`，来源显示“AI 润色”
- 多轮会话：最近 3 轮 history 传入提示词；`那需要什么材料？` 等指代问法会结合上一轮问题检索
- 反馈闭环：每条回答可点“有帮助/没帮助”，写入 `data/feedback.jsonl`，反馈统计页显示总反馈、满意率和最近记录
- SSE 流式：`/api/ask/stream` 逐片返回，页面边收边显示，支持“停止”并保留已生成内容
- 护栏：隐私、提示注入、超范围请求在检索前被拦截，不访问知识库或模型
- 后台管理：`/admin` 支持 CSV 导入、去重、待审核、通过/拒绝；通过后才写入 FAQ 并重建索引
- 管理审计：`data/admin_audit.jsonl` 记录导入/审核/未授权访问，`/admin` 页面展示最近记录
- PWA：manifest、Service Worker 与 192/512/180 图标已注册，浏览器可安装为独立窗口
- Docker：提供 `Dockerfile`、`docker-compose.yml`；本机未安装 Docker，未执行镜像构建
- License：MIT
- 71 项单元测试全部通过（检索、归一化、多轮/反馈、模型与重排、护栏、后台/审计、Web 页面与接口、数据划分、训练平台、语义检索、孪生分词与指定数据集、公网安全）
- PPT 可被 `python-pptx` 打开，共 12 页
- 本地训练模型：`py -3 train.py` 训练 375 类 FAQ 分类与 6 类主题分类；测试集 FAQ Top-1 49.33% / Top-3 70.93%、主题准确率 88.80%（375 类、1497 样本），测试集重排 Top-1 64.60%；`/api/ml/info` ready，页面“模型重排”按钮可用（默认关闭）
- 2026-12-11 交付复核（95 条 FAQ 基线）：43 项单元测试再次全过（含本地模型 5 项；训练平台 2 项需 sklearn）；`py -3 evaluate.py` 实跑 95 FAQ / 377 样本 / 282 别名、Top-1 81.17%、Top-3 94.69%、MRR 0.8714；Web Demo 15 项接口检查（首页、视图页面、PWA 资源、`/admin`、`/api/config`、单轮问答、多轮指代、SSE 流式、`/api/metrics`、`/api/kb`、`/api/feedback/stats`、管理审计）全部通过；PPT 11 页文本指标与实跑一致
- 2026-12-12 收尾：修复训练平台训练完成后仍用旧重排模型的问题（保存模型后自动热加载，`src/training_platform.py` + `web_demo.py`），训练平台用例 7→8 项，总计 44 项单元测试全过（commit fb48d3a）
- 2026-12-12 公网加固：`/api/health`、GZip、按 IP 限流、后台令牌强制校验与启动告警、GitHub Actions CI；新增 7 项用例，总计 51 项单元测试全过
- 2026-12-12 语义检索：新增自训孪生网络（BiLSTM+Attention，InfoNCE）与 BGE-small-zh 预训练句向量两条通道，与字面 TF-IDF 加权混合（默认 0.7），候选卡展示字面/语义分项；总计 71 项单元测试全过。评估（375 条 FAQ）：TF-IDF val/test Top-1 0.6613/0.6507，孪生网络（扩数据重训）0.6400，BGE 0.7547/0.7520，混合（BGE 0.7）val/test 0.7280/0.7307；另有 QQP 指定数据集对照实验（dev 同义判定准确率 0.6552、AUC 0.6752、检索 Top-1 0.29）

## 六、当前运行方式

```powershell
cd C:\Users\SMW\faq-qa-system-fixed
py -3 web_demo.py
```

如需启用可选 AI 增强，在项目目录运行：

```powershell
.\configure_ai.ps1
```

脚本会隐藏输入 Key、写入本地 `.env`、重启 Demo 并打开页面；`.env` 不进入 Git 或提交包。

打开：

```text
http://127.0.0.1:7860/
```

本地数据管理页（CSV 导入与审核）：

```text
http://127.0.0.1:7860/admin
```

临时公网地址（按需现开，不常驻）：

```powershell
cloudflared tunnel --url http://127.0.0.1:7860
```

上一版的临时 Cloudflare Tunnel 域名已失效下线，不再公布固定地址；需要公网演示时再执行上面的命令，每次域名不同，电脑关机或隧道关闭即失效。

## 七、仓库链接

- GitHub：https://github.com/aurora-smw/faq-qa-system

> Gitee 仓库已暂停使用，仅维护 GitHub。

## 八、仍待完成（都依赖人工或外部环境，代码侧无遗留）

- 在有 Docker 的机器上执行一次 `docker compose up --build` 做真实镜像验证（本机未安装 Docker，只做了静态检查）
- 按 `docs/submission-video-script.md` 录制 1–2 分钟演示视频
- 在课程平台填写仓库链接并上传 PPT、报告和视频
- 如需长期公网访问，需要部署到稳定服务器或按需重建隧道

> 2026-12-11 复核：GitHub `master` 已与本地一致；上述四项均需人的账号或外部环境，不再是代码问题。
