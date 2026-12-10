# FAQ问答系统环境说明

## 当前验证结论

项目已经在 `C:\Users\SMW\faq-qa-system-fixed` 完成运行验证。最终采用轻量检索方案，不依赖 Sentence-BERT、scikit-learn、gradio 等重型依赖。

## 实际运行环境

- Python 启动器：`py -3`
- Web 框架：FastAPI + Uvicorn
- 数据处理：pandas
- 检索：字符级 IDF 加权 + 余弦相似度
- 前端：原生 HTML / CSS / JavaScript

## 启动方式

在项目根目录执行：

```powershell
py -3 web_demo.py
```

浏览器访问：

```text
http://127.0.0.1:7860/
```

## 已确认能力

- FAQ 知识库读取与别名展开正常
- 命令行 Demo 可运行
- 留一法评估可运行：Top-1 81.17%，Top-3 94.69%
- Web 首页返回 HTTP 200
- `/api/ask` 返回 `OK=True`、3 条候选
- 桌面端和移动端页面均完成截图验证

## 说明

早期尝试安装 Sentence-BERT、scikit-learn 等依赖时出现下载超时，因此项目已切换为当前轻量方案；该方案不需要上述重型依赖。
