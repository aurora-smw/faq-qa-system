# FAQ 问答系统提交材料清单

## 一、仓库链接

项目已上传到 GitHub：

```text
GitHub：https://github.com/aurora-smw/faq-qa-system
```

本地项目目录：

```text
C:\Users\SMW\faq-qa-system-fixed
```

## 二、建议提交的核心文件

```text
faq-qa-system-fixed/
├─ app.py
├─ web_demo.py
├─ evaluate.py
├─ train.py
├─ requirements.txt
├─ requirements-ml.txt
├─ README.md
├─ data/
│  └─ faq_knowledge_base.csv
├─ src/
│  ├─ data_utils.py
│  ├─ retriever.py
│  ├─ ml.py
│  ├─ training_platform.py
│  └─ __init__.py
├─ web_static/
│  ├─ app.css
│  └─ app.js
├─ docs/
│  ├─ final-project-report.md
│  ├─ demo-flow.md
│  ├─ submission-video-script.md
│  └─ submission-checklist.md
└─ FAQ-defense-final-submission.pptx
```

## 三、PPT 文件

最终提交版 PPT：

```text
C:\Users\SMW\faq-qa-system-fixed\FAQ-defense-final-submission.pptx
```

PPT 内容包括：

- 项目背景与目标
- 数据集建设：95 / 377 / 282
- 字符级 IDF 轻量检索技术路线
- 本地训练模型（FAQ/主题分类）与训练/验证/测试划分
- 本地模型训练平台 5 页（数据管理 / 模型配置 / 训练管理 / 模型管理 / 推理预测）
- 系统架构
- App 式 Web Demo 交互
- Top-3 候选解释
- 留一法 Top-1 / Top-3 准确率
- 内置知识库浏览与效果评估页（主题筛选 / 搜索 / 曲线 / 分桶 / 方案明细 / 本地模型曲线）
- 创新点与总结

## 四、1–2 分钟演示视频

演示视频建议按照以下脚本录制：

```text
docs/submission-video-script.md
```

视频建议命名：

```text
FAQ-demo-video-1min.mp4
```

## 五、运行方式

进入项目目录：

```powershell
cd C:\Users\SMW\faq-qa-system-fixed
```

安装依赖：

```powershell
py -3 -m pip install -r requirements.txt
```

启动网页：

```powershell
py -3 web_demo.py
```

浏览器访问：

```text
http://127.0.0.1:7860/
```

## 六、当前验证结果

数据统计与评估：

```text
faq_count: 95
expanded_question_count: 377
alias_count: 282
eval_sample_count: 377
eval_method: leave-one-out
top1_accuracy: 0.8117
top3_accuracy: 0.9469
mrr: 0.8714
```

> 复核：2026-12-11 重新执行 `py -3 evaluate.py` 与 71 项单元测试，以上为本次实跑结果（标准问法 Top-1 85.07%，别名问法 Top-1 57.75%）。

训练平台（Web Demo 左侧“模型训练”5 页）：数据管理展示 747/375/375 划分与 6 主题分布，模型配置提供 LR/RF/KNN，训练管理实跑约 11 秒并输出日志/损失曲线，模型管理保存/加载模型，推理预测返回类别与 Top-3 概率。

本地训练模型（`py -3 train.py`，测试集）：FAQ 分类 Top-1 **49.33%** / Top-3 **70.93%**，主题分类准确率 **88.80%**，重排 Top-1 **56.00% → 59.47%**；划分 747/375/375，测试集覆盖 375/375 个 FAQ。

Web Demo：

```text
首页可访问：HTTP 200
API 可访问：OK=True
Top-3 候选返回：3 条（按 FAQ 去重）
```

## 七、提交前检查

- [x] 仓库可以打开
- [x] README 已更新
- [x] `data/faq_knowledge_base.csv` 已提交
- [x] `web_demo.py` 已提交
- [x] `src/` 源码已提交
- [x] `train.py`、`src/ml.py`、`src/training_platform.py` 与 `data/models/`、`data/splits/` 已提交
- [x] `web_static/` 前端资源已提交
- [x] `docs/` 文档已提交
- [x] `FAQ-defense-final-submission.pptx` 已提交
- [ ] 1–2 分钟演示视频已上传
- [ ] 提交页面填写仓库链接、PPT 和视频
