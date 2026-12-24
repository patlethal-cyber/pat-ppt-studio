# Pat’s PPT Studio

一个面向中文售前方案、培训课件和工作汇报的 [Agent Skill](https://agentskills.io/specification)。同一份合同可以用人物动作教新人找条件，也可以用细线与日期帮助审阅者发现遗漏。本技能指导 AI 先理解听众和材料，选定画风，再构思具体画面。

**v1.1.0** · [技能入口](skills/pat-ppt-studio/SKILL.md) · [美术指导](skills/pat-ppt-studio/references/art-direction.md) · [视觉构思](skills/pat-ppt-studio/references/visual-conception.md) · [绘图](skills/pat-ppt-studio/references/design.md) · [成稿审阅](skills/pat-ppt-studio/references/aesthetic-review.md) · [中文表达](skills/pat-ppt-studio/references/editorial.md) · [原生动画](skills/pat-ppt-studio/references/motion.md) · [改稿与交付](skills/pat-ppt-studio/references/release.md)

## 同一份虚构合同，五种设计方向

给谁看、希望读者得到什么，决定了如何表现。下表链接到虚构合同样稿的局部，插画由 AI 生成。参考板只展示笔法、字形和色彩关系。换客户时保留适用的经验，重新选择主体、证据和结构。

| 方向 | 观察重点 | 样本 |
| --- | --- | --- |
| [卡通教学插画](skills/pat-ppt-studio/references/styles/illustrated-education.md) | 让视线和手势指向条款 | [人物与单据](skills/pat-ppt-studio/assets/moodboards/illustrated-education.png) |
| [商业产品插画](skills/pat-ppt-studio/references/styles/commercial-product.md) | 用同一视角、材质和光源表现产品能力 | [产品造型](skills/pat-ppt-studio/assets/moodboards/commercial-product.png) |
| [咨询研究报告](skills/pat-ppt-studio/references/styles/consulting-research.md) | 让读者按位置核对每项证据 | [条款与判断](skills/pat-ppt-studio/assets/moodboards/consulting-research.png) |
| [技术咨询方案](skills/pat-ppt-studio/references/styles/technical-advisory.md) | 画准请求、回传和系统边界 | [双向消息](skills/pat-ppt-studio/assets/moodboards/technical-advisory.png) |
| [投资研究与编辑设计](skills/pat-ppt-studio/references/styles/investment-editorial.md) | 用字形与空间区分结论和注释 | [数字与排版](skills/pat-ppt-studio/assets/moodboards/investment-editorial.png) |

同一品牌的两次培训也可以分别采用插画和研究报告的画风。还可以沿用指定模板，或选择样本之外的新方向。

## 安装和调用

可以从 [v1.1.0 发布页](https://github.com/patlethal-cyber/pat-ppt-studio/releases/tag/v1.1.0) 下载专用 ZIP。解压后把含有 `SKILL.md` 的 `pat-ppt-studio` 文件夹放到 Codex 的技能目录。已有同名版本时先备份本地改动，替换该目录后在新会话中使用。首次安装也可让 Codex 安装指定版本。

```text
$skill-installer 从 https://github.com/patlethal-cyber/pat-ppt-studio/tree/v1.1.0/skills/pat-ppt-studio 安装技能。
```

也可以将仓库内的 `skills/pat-ppt-studio` 目录复制到支持 Agent Skills 的助手的技能目录。脚本使用 Python 3.9+ 和 lxml 5.3–6.x。需要程序图布局时另需 Node.js 18+。在仓库根目录运行以下命令可安装 Python 依赖并验证脚本。推荐在独立虚拟环境中执行。

```sh
python3 -m pip install -r requirements.txt
python3 -m unittest discover -s tests -v
node --test tests/layout.test.mjs
```

打开新会话，指定原始资料和任务。下面是一次视觉改稿请求。

> 用 $pat-ppt-studio 参照我提供的模板重做培训课件。整套检查，第 6 页是例子。正文一个字都不要改。流程图保留为可编辑对象，讲到校验环节时同时显示两项检查。

也可以先比较构思，再决定是否制稿。

> 用 $pat-ppt-studio 为两类听众设计同一件事。检修团队每隔三小时测一次温度，一次持续 20 分钟的异常可能没有被记录。分别给新员工和管理层构思一页，沿用同一品牌。只讨论画面，先不制作文件。

## 离线看图

从制稿工具导出 PNG 或 JPEG，按希望看到的顺序传入。生成的本地 HTML 可以并排比较、模糊看主次、放大和切换原页。图片嵌入文件内，按原资料的范围保管。这个脚本只需要 Python 标准库。

```sh
python3 skills/pat-ppt-studio/scripts/review.py review.html page-01.png page-02.png
```

[阅读审阅方法](skills/pat-ppt-studio/references/aesthetic-review.md) 或用[七组任务](tests/visual-cases.md)检查新材料、条件变化、用户手改和风格迁移。自动化测试检查文件和绘图逻辑，审美与内容需要看成稿。

## 原生动画练习

做一份仅有两页的仓储培训 PPT。在第 2 页写“入库复核”，用选择窗格把四个顶层对象分别命名为 `scan-inbound`、`check-stock`、`check-address`、`print-label`。把文件另存到工作目录。以 `source.pptx` 为例，使用包内的计划和独立验收要求执行三次点击。

```sh
S=skills/pat-ppt-studio
python3 "$S/scripts/deck.py" inspect source.pptx --names
python3 "$S/scripts/motion.py" apply source.pptx "$S/assets/plan.json" show.pptx
python3 "$S/scripts/deck.py" check show.pptx "$S/assets/checks.json"
python3 "$S/scripts/deck.py" diff source.pptx show.pptx --lock-text --only 2
```

预期先出现扫描动作，再同时出现库存和地址校验，最后显示标签打印。试着只改计划，把地址校验挪到第三次点击，另存结果后再核对原条件。程序仍能生成合法动画，独立检查会指出顺序不符。

## v1.1.0 能力范围

| 任务 | 交给 AI 助手 | 随包工具 |
| --- | --- | --- |
| 视觉风格 | 分开判断模板、品牌、审美与内容，按需选择风格参考板 | 列出版式、母版、页内显式字体和颜色 |
| 内容与图示 | 从业务对象和关键条件比较不同构思 | 保留原有布局，新增自由位置、嵌套、显式端口与折点计算 |
| 分步演示 | 决定每次点击的目的 | 为静态页写入原生淡入动画，检查对象名称与先后关系 |
| 语言与改稿 | 结合事实校对中文，检查整篇、章节和单页逻辑 | 比对文字、备注、页面结构、直接引用的媒体和隐藏状态，提示可能的编辑残留 |

原有 `arrange()`、`inspect`、`diff`、`check` 和 `motion.py apply` 保持兼容。制作 PPTX、联网、文生图和渲染依赖宿主能力。脚本处理普通未加密、过渡格式的 PPTX，仅读写指定的本地文件。动画写入需要新的文件名，不覆盖已有时间线。对比按演示顺序匹配，插删页需先确认对应关系。检查通过后还要看图并实际放映。

## 参考

设计时研究了 [PPT Master](https://github.com/hugohe3/ppt-master) 的模板与动画工作流和 [baoyu-slide-deck](https://github.com/JimLiu/baoyu-skills/tree/main/skills/baoyu-slide-deck) 的参考图管理方法。代码独立实现，不依赖这两个项目。原生动画使用 [PresentationML timing](https://learn.microsoft.com/en-us/dotnet/api/documentformat.openxml.presentation.timing) 与 [animEffect](https://learn.microsoft.com/en-us/dotnet/api/documentformat.openxml.presentation.animateeffect)。
