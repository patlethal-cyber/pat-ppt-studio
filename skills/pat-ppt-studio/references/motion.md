# 根据讲解顺序编排原生淡入

1. 确定第一帧要保留的对象。标题、图例、旧流程通常先出现，下面的点击序列中省略这些对象。为每次点击写明听众需要看懂的新内容。
2. 在 PowerPoint 选择窗格或制图程序中给需要单独控制的顶层对象取唯一名称。图和说明可以组成一个组，也可以在同一次点击中列出多个对象。使用 inspect 的 --names 核实名称。
3. 以 [仓储示例](../assets/plan.json) 为例，第二页先展示扫描，再同时显示库存和地址检查，第三次出现打印标签。示例中的页码、动作和文字都要按本次要求修改。序号按文件中的实际放映顺序计数，包含隐藏页。
4. 在本地工作区创建独立计划和验收条件。验收条件来自客户原要求，不能从输出反推。下列命令假定从技能根目录运行。

```sh
python3 scripts/deck.py inspect static.pptx --names
python3 scripts/motion.py apply static.pptx plan.json show.pptx
python3 scripts/deck.py check show.pptx checks.json
python3 scripts/deck.py diff static.pptx show.pptx --lock-text
```

仅支持无时间线的普通 PPTX 页面。每个对象只能进入一次，每次点击的第一个对象由点击触发，同组其余对象同时出现。名称有歧义、目标不存在、目标页已有动画、带签名或输出已存在时停止。脚本不会自动拆组。核对脚本按对象顺序读取本工具生成的简单序列，无法证明复杂外部时间线和实际放映时长。最后应在 PowerPoint 中检查首屏、逐次点击、返回上一页和最终画面。
