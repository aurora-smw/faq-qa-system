# FAQ项目最终交付清单

## 一、项目代码

- `app.py`：命令行 FAQ 问答程序
- `web_demo.py`：App式 FastAPI Web Demo
- `evaluate.py`：FAQ 数据统计脚本
- `src/data_utils.py`：FAQ 数据加载与别名扩展
- `src/retriever.py`：轻量文本匹配检索器
- `data/faq_knowledge_base.csv`：校园教务 FAQ 知识库

## 二、项目文档

- `README.md`：项目说明
- `docs/task-book.md`：项目任务书
- `docs/report-template.md`：报告模板
- `docs/implementation-plan.md`：实施计划
- `docs/environment-status.md`：环境状态说明
- `docs/project-report-draft.md`：报告草稿
- `docs/final-project-report.md`：课程大作业正式报告

## 三、答辩材料

- `docs/ppt-outline.md`：PPT 提纲
- `docs/ppt-full-script.md`：正式答辩 PPT 讲稿版
- `docs/ppt-short-slides.md`：精简上屏版
- `docs/ppt-layout-guide.md`：逐页排版建议
- `docs/ppt-fast-10-slides.md`：10页答辩速讲版
- `docs/ppt-final-style-10-slides.md`：10页最终成品风格文案
- `docs/defense-script.md`：答辩讲稿
- `docs/demo-flow.md`：演示流程
- `docs/defense-qa.md`：常见答辩问题与回答

## 四、PPT 文件生成状态

正式答辩 PPT 已成功生成，但由于当前环境中 Python / PowerShell 对工作区路径写入二进制文件异常，最终 `.pptx` 文件暂存在系统临时目录。

PPT 临时路径：

```text
C:\Users\SMW\AppData\Local\Temp\FAQ-defense-presentation-10-slides.pptx
```

base64 备份路径：

```text
C:\Users\SMW\AppData\Local\Temp\FAQ-defense-presentation-10-slides.b64.txt
```

相关说明：

- `docs/ppt-delivery-note.md`

## 五、验证结果

已确认：

- FAQ 知识库共 80 条标准 FAQ
- 展开后共 316 条检索问题样本
- 其中包含 236 条别名问法
- 命令行程序已成功启动并退出
- App式 Web Demo 曾成功启动并响应首页及问答接口
- PPT 文件已成功生成到临时目录
- PPT 可被 `python-pptx` 打开
- PPT 共 10 页
- PPT 文本元素总数为 65 个
- 每页均包含文本内容

未完成：

- PPT 未能稳定复制回工作区目录
- Office 渲染工具未能完成视觉检查

## 六、当前环境限制说明

当前环境存在如下限制：

1. DSH `write` 工具可以写入文本文件；
2. Python / PowerShell 可写入系统临时目录；
3. Python / PowerShell 对工作区路径写入或复制二进制文件时会失败；
4. 因此 PPT 最终文件保存在临时目录，工作区内仅保留生成脚本、文案与交付说明。

## 七、建议提交方式

如果需要提交作业材料，建议打包以下内容：

1. 整个 `faq-qa-system` 项目目录；
2. 临时目录中的 PPT 文件：
   `C:\Users\SMW\AppData\Local\Temp\FAQ-defense-presentation-10-slides.pptx`；
3. 正式报告：`docs/final-project-report.md`；
4. 答辩相关材料：`docs/ppt-final-style-10-slides.md`、`docs/defense-script.md`、`docs/demo-flow.md`、`docs/defense-qa.md`。
