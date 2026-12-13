# FAQ答辩PPT生成与交付说明

> 历史文档：对应早期 10 页规划/旧版 PPT，已被 12 页最终演讲版取代（根目录 `FAQ-defense-final-submission.pptx`）。


## 生成结果

正式答辩PPT已生成到项目根目录：

```text
C:\Users\SMW\faq-qa-system-fixed\FAQ-defense-final-submission.pptx
```

## 结构检查

- 幻灯片总数：11页
- 已用 `python-pptx` 重新打开并检查
- 每页均包含文本内容
- 第8页已加入留一法准确率：Top-1 81.17%，Top-3 94.69%
- 第8页右侧已加入“效果评估”面板截图和方案对比说明

## 视觉检查

已使用 `office_render` 对第1、3、4、5、6、8、9、10页完成渲染检查：

- 技术路线页：IDF 加权与 FAQ 去重文案正常，无溢出
- 验证结果页：四项指标与效果评估页截图显示完整，无重叠
- 创新点页：已补充“App 式交互 + 内置效果评估”
- 总结页：仓库、PPT、本地 Demo 链接显示正常

## 交付状态

PPT 已保存在项目根目录，可作为最终答辩文件提交。若需要修改，可使用项目中的 `create_defense_ppt.py` 重新生成，或直接用 `python-pptx` 编辑。
