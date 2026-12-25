# 多宿主制稿、视觉资产与排版规范

本技能面向 Codex、Antigravity、Claude Code、DSH 及任何兼容 [Agent Skills](https://agentskills.io/specification) 的助手，不绑定单一宿主的私有制稿能力。

## 让视觉占比真正达到 55–65%：三类视觉资产协同

不要把 `python-pptx` / `pptxgenjs` 当成「画矩形放文字」的排版器。高完成度页面由**真实视觉资产 + 原生可编辑文字/数据层**共同构成：

| 视觉需求 | 首选制作手段 | 可编辑分层要求 |
| --- | --- | --- |
| 封面主视觉、工业渲染、业务场景、人物教学插画、3D 微缩物件 | **主动调用宿主文生图工具**（如 Codex `imagegen`、Antigravity `image-generator` 等），生成与页面底色融底或纯白/透明背景的主体图 | 提示词明确要求**画面无文字、无数字、无乱码气泡**；标题、数值、对话气泡与标注全部放在原生 PPTX 图层 |
| 统一风格矢量图标、定制工程剖面、折角单据、设备结构、地图干线、流畅曲线与非标准图形 | 编写极简干净的 **SVG**，通过 `python3 scripts/svg_asset.py` 批量转为 **3× 透明底 PNG**（自动调用 `resvg`/`rsvg-convert`/`cairosvg`/`playwright`） | SVG 只画精确几何、线稿、路径与图标，**中文说明、数值与图例仍由原生 PPTX 文本框承担**，确保文字随时可改 |
| 标准柱状/折线/条形图、精确数值表、连接线、标题与核心 KPI | **原生 PPTX 图表、原生表格与原生形状** | 保留可编辑工作簿、精确对齐与统一色板；短流程箭头直接用原生线条以便配合 `wipe` 方向动画 |

### 批量生成透明底 SVG 资产示例

写一份临时清单 `svgs.json`，一次启动浏览器批量产出所有图标与定制矢量图（通常 1–2 秒完成）：

```sh
python3 scripts/svg_asset.py --batch svgs.json
# 或单张导出并自动裁切透明边距：
python3 scripts/svg_asset.py icon_truck.svg icon_truck.png --scale 3 --trim
```

`svgs.json` 格式：`{"jobs": [{"input": "truck.svg", "output": "truck.png", "width": 160, "height": 110, "scale": 3, "trim": true}]}`。

## 按任务选择制稿路径

- **新稿或整套重构**：宿主原生可编辑工具或 `python-pptx` / `pptxgenjs` + 文生图 + `svg_asset.py` + `motion.py` + `render.py`。
- **基于企业模板或局部改稿**：先 `deck.py inspect source.pptx --theme --names --geometry`，在原模板副本上克隆版式或定点修补 XML，保护母版、标志、手改与未指定页动画，改后跑 `deck.py diff --only --lock-text`。

## 跨平台中英文与数字字体搭配

**制稿时必须对每个 run 同时设置 `a:latin` 和 `a:ea`（东亚字体）**，否则 PowerPoint 在不同系统上会静默回退导致行宽漂移。

| 角色 | 首选（跨平台稳定） | macOS / Linux 备选 | 使用要点 |
| --- | --- | --- | --- |
| 现代无衬线中文（正文/咨询/技术） | `Microsoft YaHei` | `PingFang SC` / `Noto Sans CJK SC` | 正文 12–15 pt，行距 1.3–1.45；标题与正文拉开 ≥1.6× 尺度 |
| 编辑衬线标题（投研/出版物） | `Songti SC` / `Source Han Serif SC` | `Noto Serif CJK SC` / `SimSun` | 用于主标题或核心金句，正文仍配无衬线保清晰 |
| 大号数字与 KPI 指标 | `DIN Alternate` / `Bahnschrift` | `Helvetica Neue` / `Arial` | 数字与中文单位分 run 设置字号字重，制造强烈尺度反差 |
| 技术标签、刻度、字段名 | `Menlo` / `Consolas` | `SF Mono` / `DejaVu Sans Mono` | 仅用于短标签、坐标刻度、时间点与页码 |

制图前调用 `scripts/layout.py`（或 `layout.mjs`）的 `estimate_text_box` 预检中文折行与孤立标点（`，。；：`、单字孤行），调用 `check_scene` 预检越界与重叠。

## 消除「框中框」「文字墙」与「侧栏复读」

- **一个页面不套多层白底灰框**：优先用大留白、0.5–0.75 pt 细分隔线、色带和精准对齐组织信息；只有在表达物理/系统边界时才画外框。
- **每个标签只写短词组，绝不写整段散文**：节点标签控制在 **6–16 字**，把背景解释留给现场讲稿（备注区 `notes`），不要全倒在画布上。
- **绝不用侧栏或底表复读主图**：主图已经讲清的流程或范围，不要在右侧卡片或底部表格里再重复一遍。
- **动画分组规范**：同一次点击出现的元素放进同一个顶层 `p:grpSp` 并赋予唯一 `cNvPr@name`；需要沿流向展开的箭头/曲线单独命名以启用 `wipe(right/left/down/up)`。
