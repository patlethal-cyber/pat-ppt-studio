# 更新记录

## [v1.3.0](https://github.com/patlethal-cyber/pat-ppt-studio/releases/tag/v1.3.0)

本次正式版包含自 [v1.1.0](https://github.com/patlethal-cyber/pat-ppt-studio/releases/tag/v1.1.0) 以来的更新。[查看版本差异](https://github.com/patlethal-cyber/pat-ppt-studio/compare/v1.1.0...v1.3.0)

### 从原始材料开始

- 可以只给文档、数据、会议纪要或旧稿，再用一句话说明需求。助手先读材料，目标明确时直接制作。关键分歧会改变整份稿件时，先问最重要的一件事，等用户回复。
- 用户可以回复“你定”或明确要求直接制作。设计简报、版式选择和动画编排交给助手处理。指定模板、修改范围或锁定文字的要求优先。
- 按使用场景区分现场讲解和独立阅读。现场稿安排连续的讲解步骤，静态阅读稿在页面上保留读者需要的完整信息。

### 制作与检查工具

- `deck.py inspect` 可查看主题、字体、版式占位符和对象坐标。`audit` 支持现场与阅读两种模式，`check` 可检查最低点击次数、图表数量和切换方式。
- `motion.py` 增加方向擦除、退出、延迟、顺序触发及 Morph 等页间切换，支持把单页动画展开为分步检查稿。
- 新增 Python 布局工具和 SVG 栅格化脚本，补充中英文排版测量及布局预检。原有 JavaScript 布局工具继续可用。
- `render.py` 支持本机导出预览、整稿拼图、模糊图和点击状态。中间文件使用独立目录，导出时保护已有的同名 PDF 与审阅 HTML。PowerPoint 只操作本次匹配到的暂存文稿。

### 升级

下载[技能安装包](https://github.com/patlethal-cyber/pat-ppt-studio/releases/download/v1.3.0/pat-ppt-studio-v1.3.0.zip)，备份本地改动后替换原技能目录，在新会话中调用。详见[安装与使用](docs/usage.md)。

### 下一版计划

1. **区分事实、推断和建议。** 对看似重叠的业务记录，明确哪些已有证据支持合并，哪些需要当事人确认。
2. **提高视觉自检可靠性。** 重点检查文字与图形遮挡、图表能否读懂，以及页面设计预算与脚本预警之间的差异。

## [v1.1.0](https://github.com/patlethal-cyber/pat-ppt-studio/releases/tag/v1.1.0)

引入五套视觉风格和虚构案例参考图，增加不规则图示布局、端口定位和离线看图工具。

## [v1.0.0](https://github.com/patlethal-cyber/pat-ppt-studio/releases/tag/v1.0.0)

首个公开版本提供中文制稿与改稿指引、图示布局、原生点击动画和交付检查。
