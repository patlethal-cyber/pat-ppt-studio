# 安装与使用

[返回首页](../README.md) · [v1.3.0 发布页](https://github.com/patlethal-cyber/pat-ppt-studio/releases/tag/v1.3.0) · [更新记录](../CHANGELOG.md)

## 安装 v1.3.0

1. 下载 [pat-ppt-studio-v1.3.0.zip](https://github.com/patlethal-cyber/pat-ppt-studio/releases/download/v1.3.0/pat-ppt-studio-v1.3.0.zip)，解压后保留完整的 `pat-ppt-studio` 文件夹。使用仓库源码时，取 [skills/pat-ppt-studio](../skills/pat-ppt-studio) 目录。
2. 将文件夹放入助手的技能目录。升级前先备份旧目录和自己的修改，再替换整个文件夹，避免保留旧版脚本。
3. 检查安装目录下能否直接看到 `SKILL.md`、`agents/`、`assets/`、`references/` 和 `scripts/`。打开新会话，附上材料并按助手的调用方式指定技能。

| 使用环境 | 安装位置或调用方式 |
| --- | --- |
| Codex | `~/.codex/skills/pat-ppt-studio/`，新会话中用 `$pat-ppt-studio` 调用 |
| Antigravity 项目 | 项目内的 `.agents/skills/pat-ppt-studio/`，也可以让助手直接读取工作目录中的 `pat-ppt-studio/SKILL.md` |
| Claude Code | 个人目录 `~/.claude/skills/pat-ppt-studio/` 或项目中的 `.claude/skills/pat-ppt-studio/` |
| 其他支持 Agent Skills 的助手 | 将完整文件夹放入对应技能目录。助手需具备读取附件和生成文件的能力 |

Codex 也可以从指定版本安装。

```text
$skill-installer 从 https://github.com/patlethal-cyber/pat-ppt-studio/tree/v1.3.0/skills/pat-ppt-studio 安装技能。
```

## 怎么给材料

把原始记录和这次要用的版本一起发给助手。有公司模板就一并提供。知道谁要看、看完要决定什么时，补一句就很有帮助。

> 用 $pat-ppt-studio 把附件整理成明天的项目汇报。给业务负责人讲，最后要定下月试点范围。

如果只写“帮我做一份汇报”，助手会先读材料。只有答案会改变讲述方向或主要结论时，才需要确认关键问题。简短回答即可，也可以说“你定”。需要先看提纲或比较画风时，直接提出要求。

| 交付目的 | 推荐说法 | 收到后先看什么 |
| --- | --- | --- |
| 现场讲解 | 给项目组讲 10 分钟，演示异常处理步骤。 | 放映时初始画面是否清楚，每次点击是否推进讲述 |
| 独立阅读 | 发给没参会的同事自己读。 | 静态页面能否独立解释结论、单位和条件 |
| 局部改字 | 只改第 2 页交付日期，保留手改版式和动画。 | 其他页是否保留，关联日期是否另行提示 |
| 只调版式 | 第 4 页太挤，重排这一页，文字一个字也不要改。 | 原文、数字、换行与其他页面是否保持 |

助手在工作区使用[设计简报](../skills/pat-ppt-studio/assets/brief-template.md)整理判断和视觉选择。用户无需预填。生成图片与定制图形的可编辑程度不同，若某个图必须能改数据或拆开调整，请直接说明。

## 脚本环境

日常制稿由助手调用工具。需要自己运行时，先按用途配置依赖。ZIP 里是技能目录，仓库另含 `requirements.txt` 和 `tests/`。

| 用途 | 依赖 |
| --- | --- |
| 检查 PPTX、写入动画 | Python 3.9+ 和 `lxml>=5.3,<7` |
| 构建 PPTX | 使用助手自带的制稿工具，或自行选择 `python-pptx`、`pptxgenjs` 等 |
| SVG 转 PNG | 任选 `resvg`、`rsvg-convert`、CairoSVG 或带 Chromium 的 Playwright。自动裁边需要 Pillow |
| 本地预览 | macOS 上的 PowerPoint 或可执行的 LibreOffice，加 PyMuPDF 或 `pdftoppm`。拼版与模糊图另需 Pillow |
| 版面计算 | [Python 版](../skills/pat-ppt-studio/scripts/layout.py)或 [Node.js 版](../skills/pat-ppt-studio/scripts/layout.mjs)，后者使用 Node.js 18+ |

以下命令在仓库根目录运行，示例采用 macOS 或 Linux 的 shell。只安装了 ZIP 时，把 `S` 改成解压后的技能目录，直接安装 `python3 -m pip install "lxml>=5.3,<7"` 即可使用核心检查与动画功能。

```sh
python3 -m pip install -r requirements.txt
S=skills/pat-ppt-studio
```

## 常用命令

这里的 `source.pptx`、`revision.pptx` 和 `show.pptx` 代表自己的文件。按任务选用命令，每次写出时使用新文件名和独立的预览目录。

### 检查原稿，核对修改范围

```sh
python3 "$S/scripts/deck.py" inspect source.pptx --theme --names --geometry
python3 "$S/scripts/deck.py" diff source.pptx revision.pptx --only 2
python3 "$S/scripts/deck.py" diff source.pptx revision.pptx --lock-text --only 4
```

`--only 2` 允许第 2 页变化。最后一条示例适用于只调整第 4 页版式或动画且锁定正文的任务。页码从 1 开始，两个文件须有相同页数。涉及原生图表时还要核对图表数据和内嵌工作簿。

### 制图与动画

```sh
python3 "$S/scripts/svg_asset.py" diagram.svg diagram.png --scale 3 --trim
python3 "$S/scripts/motion.py" apply static.pptx plan.json show.pptx
python3 "$S/scripts/motion.py" preview-deck show.pptx 2 steps.pptx
```

先用 `inspect --names` 查实际对象名，再按[动画配置](../skills/pat-ppt-studio/assets/plan.json)的结构编写自己的 `plan.json`。这里的 `steps.pptx` 将第 2 页的开场和各次点击结果展开成静态页面。效果、方向、退出和页间切换见[动画说明](../skills/pat-ppt-studio/references/motion.md)。

### 复核成稿

```sh
python3 "$S/scripts/deck.py" audit show.pptx --mode present
python3 "$S/scripts/deck.py" check show.pptx checks.json
python3 "$S/scripts/render.py" show.pptx preview --sheet --blur --html review.html --click-frames 2
```

- `audit` 检查页面密度、复述、越界与动画覆盖。独立阅读稿用 `--mode read`。加 `--strict` 会让预警也返回非零退出码。现场页的设计预算为 280 字符，脚本在超过 320 字符时预警，需另看逐页的 `characters`。
- `check` 按你的 [checks.json](../skills/pat-ppt-studio/assets/checks.json) 核对页数、必含内容、点击次数等明确要求。示例中的对象名和词句只适用于对应示例。
- `render.py` 生成整页图、拼版、模糊图、离线审阅页和指定页的点击状态图。可添加 `--backend libreoffice` 指定后端，使用 `--keep-pdf` 保留 PDF。已有同名审阅 HTML 或要保留的同名 PDF 时，请换输出目录。
- 手头已有 PNG 或 JPEG 时，可直接运行 `python3 "$S/scripts/review.py" review.html page-01.png page-02.png`，只需 Python 标准库。

脚本通过后仍要回查关键结论的依据，并检查实际画面。遇到中文缺字或换行异常，先核对渲染环境是否安装了对应字体。静态分步图可以检查先后顺序，动画速度和转场效果请在实际放映设备上确认。

## 从源码运行测试

完整 Python 测试还会用到 Pillow 和一种可运行的 SVG 渲染后端。若选择 Playwright，可在独立 Python 环境安装 `playwright` 后运行 `python3 -m playwright install chromium`。Node.js 测试使用内置测试框架。

```sh
python3 -m unittest discover -s tests -v
node --test tests/layout.test.mjs
```

也可使用[七组画面选择练习](../tests/visual-cases.md)检查助手能否根据受众、材料变化和改稿范围调整输出。
