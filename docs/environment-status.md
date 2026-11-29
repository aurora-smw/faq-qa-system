# FAQ问答系统环境说明

## 当前验证结论
项目目录与代码骨架已创建完成，但本机当前 Python 环境尚未安装项目依赖，因此只能完成静态结构检查，暂未完成完整运行验证。

## 已确认情况
- `py -3` 启动器可用
- 项目源码文件已落盘
- FAQ知识库样例已创建
- 数据模块和检索模块结构完整

## 当前缺失依赖
根据 `requirements.txt`，运行项目前至少需要安装：
- sentence-transformers
- pandas
- numpy
- scikit-learn

## 后续启动步骤
在项目根目录执行：

```bash
py -3 -m pip install -r requirements.txt
py -3 app.py
```

## 说明
如果后续需要，我可以继续：
1. 安装依赖并做一次完整运行验证
2. 继续扩展FAQ知识库
3. 增加评估脚本
4. 增加App式 Web Demo
