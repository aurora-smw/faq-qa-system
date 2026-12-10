# FAQ项目最终交付清单

## 一、项目代码

- `app.py`：命令行 FAQ 问答程序
- `web_demo.py`：App式 FastAPI Web Demo
- `evaluate.py`：FAQ 数据统计与留一法准确率评估
- `src/data_utils.py`：FAQ 数据加载与别名扩展
- `src/retriever.py`：停用词过滤 + 字符级 IDF 加权检索器
- `src/experiments.py`：检索方案对比与评估指标
- `src/llm.py`：可选 OpenAI 兼容模型适配、提示词构造与失败回退
- `tools/build_eval_dashboard.py`：生成 `data/eval_dashboard.json`
- `data/faq_knowledge_base.csv`：校园教务 FAQ 知识库
- `data/eval_dashboard.json`：页面“效果评估”面板数据
- `web_static/app.css`、`web_static/app.js`：Web Demo 前端资源
- `.env.example`：可选模型配置示例（不含真实 Key）
- `tests/test_retriever.py`：检索器单元测试（精确命中、改写、Top-3 去重、停用词、低置信度）
- `tests/test_llm.py`：模型适配、提示词上下文与无 Key 回退测试

## 二、项目文档

- `README.md`：项目说明与运行方式
- `docs/task-book.md`：项目任务书
- `docs/report-template.md`：报告模板
- `docs/implementation-plan.md`：实施计划
- `docs/environment-status.md`：环境状态说明
- `docs/project-report-draft.md`：报告草稿
- `docs/final-project-report.md`：课程大作业正式报告

## 三、答辩材料

- `FAQ-defense-final-submission.pptx`：10页正式答辩PPT
- `docs/ppt-outline.md`：PPT 提纲
- `docs/ppt-full-script.md`：正式答辩 PPT 讲稿版
- `docs/ppt-short-slides.md`：精简上屏版
- `docs/ppt-layout-guide.md`：逐页排版建议
- `docs/ppt-fast-10-slides.md`：10页答辩速讲版
- `docs/ppt-final-style-10-slides.md`：10页最终成品风格文案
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

- 共 10 页
- 已用 `python-pptx` 重新打开检查
- 第 1、3、4、8、9、10 页已通过 `office_render` 视觉检查
- 第 8 页已加入留一法 Top-1 / Top-3 准确率与“效果评估”面板截图

## 五、验证结果

已确认：

- FAQ 知识库共 95 条标准 FAQ
- 展开后共 377 条检索问题样本
- 其中包含 282 条别名问法
- 留一法评估：Top-1 79.84%，Top-3 94.96%，MRR 0.8643
- 标准问法 Top-1 92.63%，别名问法 Top-1 75.53%
- 首页访问 HTTP 200
- API 返回 `OK=True`，候选数为 3，候选按 FAQ 去重
- `/api/metrics` 返回四种方案、置信度分桶和标准/别名对比
- App式 Web Demo 已启动并完成桌面端、移动端截图验证
- 页面内置“效果评估”面板，桌面端与移动端均无横向溢出
- 页面顶部提供“AI 增强”开关：未配置 Key 时显示为灰色未启用，点击会提示配置方式；配置后才会调用模型，失败自动回退
- 可选模型接入已用本地 OpenAI 兼容 mock 端到端验证：`ai_used=True`、`answer_origin=model`，来源显示“AI 润色”
- PPT 可被 `python-pptx` 打开，共 10 页
- 7 项单元测试全部通过（检索器 5 项 + 模型适配 2 项）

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

临时公网地址（localhost.run，可能轮换）：

```text
https://9bd941c0dcf982.app.lhr.life
```

公网链接为临时 localhost.run 隧道，电脑关机或隧道关闭后会失效，域名也可能轮换。

## 七、仓库链接

- GitHub：https://github.com/aurora-smw/faq-qa-system
- Gitee：https://gitee.com/aurora-smw/faq-qa-system

## 八、仍待完成

- 按 `docs/submission-video-script.md` 录制 1–2 分钟演示视频
- 在课程平台填写仓库链接并上传 PPT、报告和视频
- 如需长期公网访问，需要部署到稳定服务器或重新建立隧道
