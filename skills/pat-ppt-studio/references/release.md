# 版本与交付

## 两种检查范围

“比如第 3 页文字太多，整套看一下”应检查所有同类页。“只改第 3 页”要检查所有关联引用，限制实际写入。保留最新手改。页数或页序变化时先按稳定标题、图片和相邻页建立对应关系，再检查引用。来源文件、修改稿和交付稿分开存放。

## 区分验收依据

- **硬要求**来自本轮指令、固定模板或确有依据的事实约束。把能程序核查的部分写入独立的 `checks.json`，保留要求出处。若用户只要求“第 2 页至少分 3 次点击讲解”，写 `min_clicks: 3` 即可，不要把 AI 自拟的对象名列表硬编码为验收标准；仅当用户指定确切分组顺序时才使用 `clicks`。
- **设计选择**包括临时选定的主图、字号、插画数量、展示数字和点击节奏。它们可以在审阅时推翻。不要把构思或动画计划自动转换为验收条件。
- **读者判断**通过 [渲染后复核](aesthetic-review.md) 完成。结构无误的页面也可能需要重选证据。结构错误与视觉问题分开修复。

## 文件检查

从技能根目录调用。输出仅供项目内部审阅。

```sh
python3 scripts/deck.py inspect source.pptx --theme --names --geometry
python3 scripts/deck.py audit revision.pptx --mode present
python3 scripts/deck.py diff source.pptx revision.pptx --only 3,5
python3 scripts/deck.py diff source.pptx revision.pptx --lock-text
python3 scripts/deck.py check revision.pptx checks.json
```

- **audit**：量化体检单页字数（`present` 模式下 >320 字预警、>480 字报错）、页内短语重复复述（`in_slide_echo`）、全稿视觉资产占比（`zero_deck_visuals` / `low_visual_footprint`）、以及现场稿的动画连续性（`isolated_animation` / `low_animation_coverage` / `missing_transitions`）。支持 `--mode read`、`--style editorial` 与 `--strict`。

- **inspect**：依照演示顺序列出版式、母版、显式字体与颜色、图表、表格、连接线、备注、切换类型及动画次数。加 `--theme` 输出画布尺寸、主题色盘（`dk1..accent6`）、中英主题字体（含 `ea`）与各版式占位符坐标；加 `--names` 输出选择窗格对象名与详细 `click_steps`；加 `--geometry` 输出顶层对象包围盒并预警越界对象。
- **diff**：对比等页数文件，页码从 1 开始。`--only` 限制允许变动的页码；`--lock-text` 严格保护文字段落与换行。同时追踪文字、结构、备注、媒体、隐藏状态、动画步骤、页面切换、版式与母版变动。
- **check**：接受 `assets/checks.json` 所示的独立硬条件。全局支持 `count`、`clean`、`forbid`；单页支持 `contains`、`forbid`、`clicks`、`min_clicks`、`max_clicks`、`images`、`min_images`、`tables`、`min_tables`、`charts`、`min_charts`、`hidden`、`notes`、`transition`（如 `"morph"`）。默认提示编辑残留，确认严格拦截时设 `clean: true`。脚本不自动删改正文和批注。
- 返回码 `0` 表示声明检查通过，`1` 表示不符合要求，`2` 表示输入或运行错误。

## 交付前清稿

在副本中检查正文、页边、隐藏页、母版、备注、图片替代文字和文件属性。查找占位符、修改指示、版本评语、本地路径和生成提示词。打开批注面板处理旧线程，检查截图角落和旧缩略图。保留正常来源、讲者提示、业务批注范例和无障碍说明。重新打开导出文件，通过 `render.py` 核对渲染画面，并实际检查独立对象能否编辑、图表数据能否修改、所有页面能否正常放映。
