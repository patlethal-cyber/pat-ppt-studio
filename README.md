# Pat’s PPT Studio

把文档、表格、会议纪要或旧稿交给 AI 助手，用一句话说明用途，就可以开始做中文 PPT。Pat’s PPT Studio 是一套 [Agent Skill](https://agentskills.io/specification)，帮助助手梳理材料、设计画面、制作可编辑的 PPTX，并按讲解节奏安排动画。

**[下载 v1.3.0 安装包](https://github.com/patlethal-cyber/pat-ppt-studio/releases/download/v1.3.0/pat-ppt-studio-v1.3.0.zip)**　·　[安装与使用](docs/usage.md)　·　[版本变化](CHANGELOG.md)　·　[技能入口](skills/pat-ppt-studio/SKILL.md)

## 从一句话开始

将压缩包里的 `pat-ppt-studio` 整个文件夹放到助手的技能目录。以 Codex 为例，安装后应能找到 `~/.codex/skills/pat-ppt-studio/SKILL.md`。打开新会话，附上材料，试试这句话。

> 用 $pat-ppt-studio 把这几份材料做成明天开会用的 PPT。

v1.3.0 会先读材料。如果同一份材料既可用于内部复盘，又可用于客户沟通，助手可能会问“明天是给团队复盘，还是给客户介绍方案？”回答“给客户看”就够了。用途明确时直接制稿，也可以回复“你定”，让助手自行选择表达方式。

| 你要做什么 | 可以这样说 |
| --- | --- |
| 现场汇报 | 给管理层讲 10 分钟，重点是下季度要决定的两件事。 |
| 发给客户自阅 | 把这份方案做成客户能独立读懂的介绍，沿用附件里的公司模板。 |
| 修改现有 PPTX | 只改第 3 页的日期，保留我的版式和动画。其他页有同一日期的地方告诉我。 |
| 先讨论构思 | 这份培训材料怎么讲才好懂？给我两种画法，先不做文件。 |

## 同一份材料，面向不同听众

下面两张局部参考图都来自一份虚构合同。给新人培训时，可以让人物指向容易漏读的条件。给评审人员讲解时，可以把条款、日期和计算过程放在一起核对。点击图片可查看大图。

| [卡通教学插画](skills/pat-ppt-studio/references/styles/illustrated-education.md) | [咨询研究报告](skills/pat-ppt-studio/references/styles/consulting-research.md) |
| --- | --- |
| [![人物指向合同里的付款条件](skills/pat-ppt-studio/assets/moodboards/illustrated-education.png)](skills/pat-ppt-studio/assets/moodboards/illustrated-education.png) | [![把合同条件逐项对应到计算结果](skills/pat-ppt-studio/assets/moodboards/consulting-research.png)](skills/pat-ppt-studio/assets/moodboards/consulting-research.png) |

还可以参考[商业产品插画](skills/pat-ppt-studio/assets/moodboards/commercial-product.png)、[技术咨询方案](skills/pat-ppt-studio/assets/moodboards/technical-advisory.png)和[投资研究与编辑设计](skills/pat-ppt-studio/assets/moodboards/investment-editorial.png)。[美术指导](skills/pat-ppt-studio/references/art-direction.md)介绍了五种风格的选用方法。

## 制作和交付

- **可编辑内容**　文字、表格和标准图表优先使用 PowerPoint 原生对象。生成的插图和转成 PNG 的图形按图片交付，文字与数据标签可单独编辑。
- **讲解与阅读**　现场稿支持逐次点击、方向擦除和 Morph 等页间切换。传阅稿让读者在静态页面上看到完整信息。
- **改稿与复核**　可检查模板、页内对象、备注、动画和改动范围，也可生成单页预览、整稿拼图与点击前后的画面。

实际可用的生图、制稿和渲染能力取决于助手及本机环境。交付前，请核对重要结论的原始依据，并在演示设备上检查排版与放映效果。

[依赖与命令示例](docs/usage.md)　·　[动画配置](skills/pat-ppt-studio/references/motion.md)　·　[改稿与交付](skills/pat-ppt-studio/references/release.md)　·　[七组画面选择练习](tests/visual-cases.md)

## 许可与参考

本项目采用 [MIT 许可](LICENSE)。设计时参考了 [PPT Master](https://github.com/hugohe3/ppt-master) 的模板与可编辑图示思路，以及 [baoyu-slide-deck](https://github.com/JimLiu/baoyu-skills/tree/main/skills/baoyu-slide-deck) 的视觉风格与参考图管理方法。
