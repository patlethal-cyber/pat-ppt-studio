# Pat’s PPT Studio

一个面向中文售前方案、培训课件和工作汇报的 [Agent Skill](https://agentskills.io/specification)。它把模板分析、内容设计、图形与动画编排、改稿检查放进同一个工作流程。AI 助手负责理解材料和制作演示文稿，随包脚本负责可重复的文件操作。

**v1.0.0** · [技能入口](skills/pat-ppt-studio/SKILL.md) · [视觉设计](skills/pat-ppt-studio/references/design.md) · [中文表达](skills/pat-ppt-studio/references/editorial.md) · [原生动画](skills/pat-ppt-studio/references/motion.md) · [改稿与交付](skills/pat-ppt-studio/references/release.md)

## 安装和调用

在 Codex 中可以直接使用内置的安装技能。

```text
$skill-installer 从 https://github.com/patlethal-cyber/pat-ppt-studio/tree/v1.0.0/skills/pat-ppt-studio 安装技能。
```

也可以将仓库内的 `skills/pat-ppt-studio` 目录复制到支持 Agent Skills 的助手的技能目录。脚本使用 Python 3.9+ 和 lxml 5.3–6.x。需要程序图布局时另需 Node.js 18+。在仓库根目录运行以下命令可安装 Python 依赖并验证脚本。推荐在独立虚拟环境中执行。

```sh
python3 -m pip install -r requirements.txt
python3 -m unittest discover -s tests -v
node --test tests/layout.test.mjs
```

打开新会话，指定原始资料和任务。下面是一次视觉改稿请求。

> 用 $pat-ppt-studio 参照我提供的模板重做培训课件。整套检查，第 6 页是例子。正文一个字都不要改。流程图保留为可编辑对象，讲到校验环节时同时显示两项检查。

## 一个可复现的练习

做一份仅有两页的仓储培训 PPT。在第 2 页写“入库复核”，用选择窗格把四个顶层对象分别命名为 `scan-inbound`、`check-stock`、`check-address`、`print-label`。把文件另存到工作目录。以 `source.pptx` 为例，使用包内的计划和独立验收要求执行三次点击。

```sh
S=skills/pat-ppt-studio
python3 "$S/scripts/deck.py" inspect source.pptx --names
python3 "$S/scripts/motion.py" apply source.pptx "$S/assets/plan.json" show.pptx
python3 "$S/scripts/deck.py" check show.pptx "$S/assets/checks.json"
python3 "$S/scripts/deck.py" diff source.pptx show.pptx --lock-text --only 2
```

预期先出现扫描动作，再同时出现库存和地址校验，最后显示标签打印。试着只改计划，把地址校验挪到第三次点击，另存结果后再核对原条件。程序仍能生成合法动画，独立检查会指出顺序不符。

## v1 能力范围

| 任务 | 交给 AI 助手 | 随包工具 |
| --- | --- | --- |
| 视觉风格 | 按实际模板或客户与会议官网决定配色、字体和版式 | 列出版式、母版、页内显式字体和颜色 |
| 内容与图示 | 将场景、关系、对照、数据分别转成合适的画面 | 计算流程、纵向步骤、泳道和矩阵布局及连线锚点 |
| 分步演示 | 决定每次点击的目的 | 为静态页写入原生淡入动画，检查对象名称与先后关系 |
| 语言与改稿 | 结合事实校对中文，检查整篇、章节和单页逻辑 | 比对文字、备注、页面结构、直接引用的媒体和隐藏状态，提示可能的编辑残留 |

制作 PPTX、联网、文生图和渲染依赖宿主能力。脚本处理普通未加密、过渡格式的 PPTX，仅读写指定的本地文件。动画写入需要新的文件名，不覆盖已有时间线。对比按演示顺序匹配，插删页需先确认对应关系。检查通过后还要看图并实际放映。

## 参考

设计时研究了 [PPT Master](https://github.com/hugohe3/ppt-master) 的模板与动画工作流和 [baoyu-slide-deck](https://github.com/JimLiu/baoyu-skills/tree/main/skills/baoyu-slide-deck) 的参考图管理方法。代码独立实现，不依赖这两个项目。原生动画使用 [PresentationML timing](https://learn.microsoft.com/en-us/dotnet/api/documentformat.openxml.presentation.timing) 与 [animEffect](https://learn.microsoft.com/en-us/dotnet/api/documentformat.openxml.presentation.animateeffect)。
