# 渲染与量化体检后再判断

改稿前记录用户硬要求和关键事实。成稿后**先跑程序量化体检，再看真实渲染图**，发现问题直接返工，不带着文字墙和孤岛动画交付。

## 第一步：程序量化体检（`deck.py audit`）

```sh
python3 scripts/deck.py audit final.pptx --mode present
# 若是纯静态阅读稿用 --mode read；若走纯排版投研编辑风可加 --style editorial
```

重点盯住 5 项硬信号，出现任意 `errors` 必须返工重排，出现 `warnings` 逐条核查：
- **`text_wall` / `text_heavy`**：现场页 > 320 字预警、> 480 字报错（必须做减法、把解释挪进备注讲稿，或拆页）。
- **`in_slide_echo`**：同一核心短语在单页 ≥ 3 个不同对象里车轱辘重复（立刻删掉复读卡片或重复表格）。
- **`zero_deck_visuals` / `low_visual_footprint`**：全稿零插图/零图表或单页视觉面积过低（立刻补充定制文生图、SVG 矢量图/图标或原生图表）。
- **`isolated_animation` / `low_animation_coverage` / `missing_transitions`**：现场稿只有 1 页有动画或零页间过渡（立刻补齐全稿连续节奏与切换）。
- **`out_of_bounds`**：对象越界。

## 第二步：一键渲染、拼版、模糊主次图与逐次点击帧

```sh
python3 scripts/render.py final.pptx preview --sheet --blur --html review.html --click-frames 1,2,3
```

多模态 Agent 依次打开以下图片独立审阅（人工可在浏览器打开 `preview/review.html`）：
1. **`preview/blur-sheet.png`（模糊主次图）**：第一眼是否落在这一页唯一的主视觉焦点上？有没有厚重表头条、装饰框或大块灰字反客为主？
2. **`preview/contact-sheet.png`（全稿拼版）**：视觉面积是否达到有效内容区的 55–65%？相邻页有没有无意义同质化？整套配色、留白、字形是否像同一位设计师的作品？
3. **`preview/slide-XX.png`（全尺寸单页）**：抹掉文字光看图形还能看懂七成吗？有没有「框中框」、侧栏复读、中文孤立标点、单字孤行、连线偏位或图内乱码字？
4. **`preview/slide-XX-clicks-sheet.png`（点击帧拼版）**：每页 Frame 0 是否干净且有提问张力？每次点击是否只推进一个明确理解增量？

## 问题定位与返工路由

| 看到的偏差 | 回到哪里大改（不要只微调字号） |
| --- | --- |
| 字数 > 350 字、读起来像 Word 摘要 | 回到 [视觉构思](visual-conception.md) 删掉多余区块与车轱辘复述，背景话放进备注 |
| 整页全是矩形方框 + 文字、缺乏视觉冲击力 | 回到 [多宿主制稿](execution.md) 调用文生图或用 `svg_asset.py` 重绘定制矢量图形与图标 |
| 只有一页有动画、翻页生硬割裂 | 回到 [全稿连续动画](motion.md) 补齐页间 `fade`/`morph` 和其余页的 2–4 步点击推进 |
| 画面准确但气质不对（像另一类材料） | 对照 [美术指导](art-direction.md) 与对应风格量化参数，调整字形、线宽、色彩面积与明暗节奏 |
| 中文折行难看、标点落行首、元素重叠 | 用 `layout.py` 预检文本盒宽与重叠，调整断句并重渲复查 |

自己完成的复核不要称为独立盲评。不要用元素数量或自评分替代真实看图判断。
