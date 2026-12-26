# 使用方式

## 典型 Prompt

- `请用 create-single-page-tech-report 把这篇论文做成一页中文技术洞察 PPT。用论文原图说明任务在哪一步受阻，沿同一个任务讲清方法，再用最直接的对照说明效果和代价。`
- `请根据这份访谈和提纲做一页技术快报，面向技术负责人。画出新旧流程的差别，区分试点计划与已验证的结果。交付可编辑 PPTX、整页预览和校验摘要。`
- `请只修订这页 PPT 的方法图和图注，按附件原稿重绘，保留分支、箭头和高亮。让我能在 PowerPoint 中移动图组、单独修改标注。`

## 输入

提供论文及图表、网页正文、新闻访谈、提纲或自拟文案，并说明目标读者和想讲清的问题。有原图、图注、数据表或来源位置时请一并附上。修订已有汇报时，附上原 PPTX，并注明修改范围、指定原稿和必须保留的原话。

作者依次启动两位不继承对话上下文的子 Agent。第一位核对技术叙述、图形与证据，第二位按固定版 Humanizer-zh 完成中文终稿。分工见[架构概览](./index.md#多-agent-职责边界)。

## 推荐流程

可把技能目录下的 `assets/PPT模板.pptx` 复制到任务目录，直接编辑标题、概览、正文和洞察。底稿保留 PowerPoint 原生参考线。自行建页时使用标题占位符，或将主标题框命名为 `Title` 或 `主标题`，便于校验器区分主标题与正文。

1. 从具体场景中的困难出发，选一个能看清关键变化的对象。沿图讲清哪一步变了，再核对结果是否直接回答最初的问题。
2. 优先引用清晰、相关的原图。缺少合适的机制图时，用 ImageGen 探索构图，按选定的设计稿或用户指定图重绘为可编辑对象。自制常规数据图用带内嵌数据的原生图表，逐项查数用原生表格。
3. 渲染完整初稿并独立审校。修订、复核后交给中文编辑定稿，作者逐项写回，再做最终校验和渲染。

## 命令入口

从工作区根目录运行环境自检。

```powershell
python skills/create-single-page-tech-report/verify_dependencies.py
```

在 Windows PowerShell 中，将下方 `$task` 指向本次任务目录。示例假设中文终稿已写入 `draft.pptx`，使用新文件名保存成品，并将预览导出到尚未创建的目录。

```powershell
$skill = (Resolve-Path -LiteralPath 'skills/create-single-page-tech-report').Path
$task = (Resolve-Path -LiteralPath (Read-Host '输入本次任务目录')).Path
$draft = Join-Path $task 'draft.pptx'
$final = Join-Path $task 'report.pptx'
$preview = Join-Path $task 'final-preview'
if ((Test-Path -LiteralPath $final) -or (Test-Path -LiteralPath $preview)) {
    throw "成品或预览已存在，请为本次输出另选文件名和预览目录。"
}

python -X utf8 "$skill/scripts/normalize_groupability.py" "$draft" --output "$final"
if ($LASTEXITCODE -ne 0) { throw "规范化失败" }
python -X utf8 "$skill/scripts/validate_single_page_report.py" "$final"
if ($LASTEXITCODE -ne 0) { throw "结构校验失败" }
& "$skill/scripts/render.ps1" -Deck "$final" -Output "$preview"
```

省略 `--output` 会原地更新输入文件。初稿和终稿应使用不同的预览目录。缺少本机 PowerPoint 时，改用可用的渲染器检查终稿，在摘要中说明未完成 PowerPoint 实测。脚本覆盖范围见[依赖说明](./dependencies.md#产物校验覆盖)。

如需将成品合入多页稿，可额外检查指定正文页的边界。示例中 `$deck` 为多页文件，`--slides` 按实际放映顺序指定页码，省略时检查全部页面。单页交付仍使用上面的完整校验。

```powershell
$deck = Join-Path $task 'deck.pptx'
python -X utf8 "$skill/scripts/validate_single_page_report.py" "$deck" --guides-only --slides '3-9,11-31'
```

## 输出

默认在当前工作根目录的 `create-single-page-tech-report/` 子目录保存文件。父 Agent 已分配任务目录时沿用该目录。交付一页可编辑的 PPTX、从该文件导出的整页预览（示例为 `final-preview/P1.png`）和简短校验摘要。摘要注明初审结论、中文终稿写回核对结果、证据与环境限制。

任务目录保留所选原图及出处、设计原稿和审校结论。仅在用户指定正式路径时将最终文件保存到该位置。

## 完成标准

- 严格一页，无动画。保留模板尺寸 `12196763 × 6858000 EMU`，或用标准宽屏 `12192000 × 6858000 EMU`。
- 主标题在上横线以上。概览、图表、洞察、来源和脚注均在上横线以下、左右与底部参考线以内。中竖线仅辅助对齐。放映时不显示参考线。
- 放映时能沿图说清问题、方法与效果，读出比较条件和证据局限。来源与必要限定可在页面及讲者备注中核对。
- 独立初审和中文定稿均已完成，授权范围内的可编辑中文与终稿逐项一致。局部修订时核对范围外的图文和版面保持原样。审校、固定版指南阅读或定稿未完成时标为草稿并注明原因。
- 新制可编辑中文用微软雅黑，英文和数字用 Arial。正文一般为 9–12 pt，最大 13 pt。多行文字每段显式使用 `150%` 行距，包括自动折行。
- 结构校验通过，已在最终预览中核对字体、颜色、图注、自动换行和连线，未发现溢出或遮挡。
- 在副本中实测文字编辑和整框改色，移动图组时标注、连线跟随。有原生数据图表时，修改一个数据点并确认图形同步更新。
