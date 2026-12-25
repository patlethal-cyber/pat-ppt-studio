# 品牌、构图与制图

## 品牌和作品参考各管什么

有模板时，先运行 `python3 scripts/deck.py inspect source.pptx --theme --names --geometry`，一次性提取画布尺寸、主题色盘（`dk1/lt1/accent1..6`）、中英主题字体（含东亚 `ea` 字体）与全部母版版式占位符坐标。再按封面、章节、普通页与密集页看实际渲染样张，区分母版继承与页内覆盖。原样保留时直接使用对应版式；只继承品牌时保留识别特征与有效比较坐标，释放正文空间，不要默认清空标题以外的全部对象。标清原稿中要保留的事实、用户手改、共享资源、动画和不可移动的区域。

没有模板时，检索客户官网的品牌资料、当届主办方的会议模板与议程，检索只用公开名称和年份。分别记下官方要求、网页观察和自行选择。缺少可靠来源时按现有材料和场合决定，说明影响交付的假设。不要把自选配色称为官方标准。

依 [美术指导](art-direction.md) 确定笔法，依 [视觉构思](visual-conception.md) 设计每页，具体制稿与中文字体规范见 [多宿主制稿与排版](execution.md)。不同听众使用同一品牌时，允许改变画风。精确复刻指定版式的任务优先满足原要求。

## 试排和制作

- 用真实的长标题、混排产品名和带单位的数字试排。同时设置 `a:latin` 和 `a:ea` 字体，核对中英文基线、字重、标点避让和实际字宽。用对齐、细线与成组留白建立秩序，避免到处堆叠「框中框」和复读主图的文字侧栏。
- 封面和需要情境的页面可主动生成主体或场景。图像指令写明具体动作、镜头、光照、空间、材质、风格参照的用途、文字预留和裁切范围。**关键术语、数字与对话气泡放在原生可编辑图层，不要烧进位图。** 生成后看缩略图与局部细节，按实际主体重排。跨页插画保持笔法和角色特征，保留素材与引用页映射记录。
- 需要精确关系时，按具体业务对象绘制程序图。文件可以有行列、折角和逐字段标记，设备可以有真实部件、接口与局部剖面。依任务混用原生形状、定制矢量、文生图和真实材料局部。真实界面、数字和文字以原始证据为准，不能让生成图补造。放大细节时保留上下文定位。
- 重要文本、关键数值、图表数据与关系尽量可编辑。原生图表核对工作簿、单位、分母和刻度。允许全页只用精排文字、数字或线稿。动画按 [讲解状态](motion.md) 组织，单独检查阅读版与点击帧。

## 自由位置、文本测宽与重叠预检（Python / Node 双版本）

构思完成后，按宿主环境选用纯 Python 版 `scripts/layout.py` 或 Node.js 版 `scripts/layout.mjs`（接口一一对应）：

- `place_scene` / `placeScene`：接受设计画布坐标和目标区域，等比缩放并居中放置；允许错落与嵌套，只连接显式声明的 `links`（支持自定义端口 `0..1` 与画布内折点 `via`）。
- `arrange`：仅用于确实规整的等列数据（`flow` / `stack` / `lanes` / `matrix`）；并列或嵌入关系不要凭相邻次序补成流程。
- `estimate_text_box` / `estimateTextBox`：按中英文字符宽估算折行行数与所需盒高，提前预警行首孤立标点（`，。；：`）与末尾单字孤行。
- `check_scene` / `checkScene`：预检对象是否越界、子项是否超出 `parent` 容器、非嵌套兄弟对象是否发生非预期重叠。

```python
from layout import place_scene, estimate_text_box, check_scene
pos = lambda l, t, w, h: {'left': l, 'top': t, 'width': w, 'height': h}
scene = place_scene(
    canvas={'width': 900, 'height': 420},
    box=pos(64, 140, 1152, 500),
    items=[
        {'name': 'plant', 'position': pos(0, 0, 390, 420)},
        {'name': 'sensor', 'position': pos(210, 125, 160, 160)},
        {'name': 'service', 'position': pos(670, 125, 230, 160)},
    ],
    links=[
        {'from': 'sensor', 'to': 'service', 'fromSide': 'right', 'toSide': 'left', 'fromOffset': 0.25, 'toOffset': 0.25},
        {'from': 'service', 'to': 'sensor', 'fromSide': 'left', 'toSide': 'right', 'fromOffset': 0.75, 'toOffset': 0.75},
    ],
)
```

函数只负责几何计算与预检，实际绘制后仍须通过 `scripts/render.py` 渲染并检查真实成品。
