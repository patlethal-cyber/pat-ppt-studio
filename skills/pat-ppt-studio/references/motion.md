# 全稿连续动画编排与切换

动画不是给某一张复杂页临时打的补丁，而是**贯穿整套演示的叙事节奏**。观众在现场放映时，希望每一页都像同一位讲者在自然推进思路，而不是「第 1 页静态大字墙 → 第 2 页突然 4 次点击 → 第 3 页死回静态大表格」。

## 整套稿件的连续性原则（Deck-Level Choreography）

现场讲解、汇报或培训场景默认执行全稿动画编排；若按使用场景明显用于静态自阅或仅发文档/PDF（不要求用户说出特定口令），则整体跳过点击动画：

1. **全稿统一页间过渡（Transitions）**：
   - 第 2 页至末页默认配置统一克制的页间切换，让翻页连贯顺滑；
   - **同一对象、同一曲线或同一结构跨页延续演化时**，优先使用原生 **`morph`（平滑切换，`duration_ms: 650–800`）**；
   - 常规章节/主题切换统一使用轻柔 **`fade`（淡出淡入，`duration_ms: 350–450`）**，避免花哨旋转/弹跳。
2. **绝大多数内容页都编排 2–4 步核心推进**：
   - 短稿（3–5 页）应让**每一页内容页**都有与讲述逻辑匹配的 2–4 步点击推进；长稿动画覆盖率建议 **≥ 70%**（封面与纯章节过渡页可静态）；
   - **首帧设计**：标题、背景主视觉骨架、坐标轴或系统域表头留在首帧，让观众先看清“舞台”与“问题”；
   - **推进逻辑**：按「提出常态 → 点击揭示异常/冲突 → 点击展开机制/证据（优先用 `wipe` 沿方向展开） → 点击落出结论/数字」的节奏逐层揭示，严禁把孤立的一页做成动画孤岛。
   - 静态阅读场景整体省略点击动画，并在 `deck.py audit` 时使用 `--mode read`。

## 原生动画与切换能力（`scripts/motion.py`）

兼容简单列表与富配置对象，写入标准 PresentationML 原生时间线与切换：

- **进入效果（`entr`）**：`fade`（淡入）、`wipe`（方向擦除，`direction: "right" | "left" | "up" | "down"`，最适合箭头、曲线推进与时间轴）、`appear`（即时出现）、`fly`（轻滑入，`from_bottom/left/right/top`）。
- **退出效果（`exit`）**：`fade-out`、`wipe-out`、`disappear`。同一位置新旧状态切换时，将旧对象 `fade-out` 与新对象 `fade`（`trigger: "with"`）放进同一次点击，实现原地替换。
- **触发时序**：每组第 1 项为 `click`，后续项默认 `with`（同步），也支持 `after`（上一项结束后顺接）、`delay_ms` 与单项 `duration_ms`。
- **页间切换（`transition`）**：`"morph"` / `{"type": "morph", "duration_ms": 700, "option": "byObject"}`（自带 `fade` 兼容回退）或 `"fade"` / `{"type": "fade", "duration_ms": 400}` / `"wipe"`。

## 全稿配置示例（3 页连续编排）

```json
{
  "pages": {
    "1": {
      "duration_ms": 300,
      "clicks": [
        [{"target": "gap-zone", "effect": "wipe", "direction": "right", "duration_ms": 420}],
        [{"target": "evidence-9-of-120", "effect": "fade", "duration_ms": 320}]
      ]
    },
    "2": {
      "transition": {"type": "fade", "duration_ms": 400},
      "duration_ms": 300,
      "clicks": [
        [{"target": "arrow-push", "effect": "wipe", "direction": "right", "duration_ms": 400}],
        [{"target": "offline-cache", "effect": "fade"}],
        [
          {"target": "arrow-pull", "effect": "wipe", "direction": "left", "duration_ms": 420},
          {"target": "arrow-reply", "effect": "wipe", "direction": "right", "trigger": "after", "delay_ms": 80, "duration_ms": 420}
        ],
        [{"target": "alarm-recheck", "effect": "fade"}]
      ]
    },
    "3": {
      "transition": {"type": "morph", "duration_ms": 700, "option": "byObject"},
      "duration_ms": 300,
      "clicks": [
        [{"target": "phase1-ota-callout", "effect": "fade"}],
        [{"target": "phase2-gate-and-scope", "effect": "wipe", "direction": "right", "duration_ms": 400}]
      ]
    }
  }
}
```

## 执行与校验命令

```sh
python3 scripts/deck.py inspect static.pptx --names
python3 scripts/motion.py apply static.pptx plan.json show.pptx
python3 scripts/deck.py audit show.pptx --mode present
python3 scripts/render.py show.pptx preview --sheet --blur --click-frames 1,2,3
python3 scripts/deck.py check show.pptx checks.json
python3 scripts/deck.py diff static.pptx show.pptx --lock-text
```

## 安全边界

- 目标页已有动画或切换时默认拒绝覆盖，保护用户手改；仅当用户明确同意重做时在副本对应页加 `"replace": true`。
- 同一次点击出现的多元素优先打成一个顶层 `p:grpSp` 组合并赋予唯一名称；单独做 `wipe` 的箭头/曲线单列命名。
- 同一对象最多进入一次、退出一次，且不能先退出后进入。`render.py --click-frames` 展开的静态帧用于核对首帧与每步增量，实际放映节奏建议在 PowerPoint 放映模式中抽检。
