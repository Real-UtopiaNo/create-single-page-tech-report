# 使用方式

## 典型 Prompt

- `请使用 create-single-page-tech-report，把这篇论文整理成一页中文技术洞察 PPT，按问题、方法、效果组织，优先使用论文原图，并交付可编辑 PPTX、预览图和校验摘要。`
- `请把这份技术发布材料做成一页事件快报，标题直接总结事件，正文突出关键动作和量化结果，底部给出面向技术决策者的洞察启示。`
- `请修订这份单页技术汇报，保持一页和无动画，修复信息层级、溢出、遮挡及证据边界问题。`

## 输入

| 输入 | 说明 |
| --- | --- |
| 来源材料 | 论文 PDF、结构化解析结果、网页正文、Markdown、技术结果或新闻材料。 |
| 附带资产 | 原始图片、图表、表格、图注和来源定位。 |
| 目标读者 | 研究者、技术负责人或技术路径决策者。 |
| 输出路径 | 未明确指定时，使用 `.tmp/runs/<run-id>/create-single-page-tech-report/`。 |

请在当前 Agent Runtime 中允许启动一个无继承上下文的审校子 Agent。新制和修订任务都包含独立中文文案审校。

## 推荐流程

1. 阅读 `SKILL.md` 并盘点来源材料及附带资产。
2. 区分论文与事件快报，确定一句话标题和完整事件概览。
3. 选择两栏、三栏、四栏或纵向卡片布局。
4. 优先使用来源原图；没有相关原图时再使用 ImageGen 或可编辑基础图形。
5. 创建完整、可编辑的 PPTX 初稿。使用底稿时保持原尺寸 `12196763 × 6858000 EMU`。从零建页也可用标准宽屏 `12192000 × 6858000 EMU`（96 DPI 下为 `1280 × 720 px`）。两种画布使用相同的磅值边界。
6. 把初稿 PPTX、渲染预览、可定位的页面文字、原始材料和修订范围交给审校子 Agent。子 Agent 按固定版本的 Humanizer-zh 审阅标题、概览、正文、图注、可编辑图表标签和底部洞察，回传改稿建议及证据疑点。
7. 主 Agent 对照来源核对建议，写回 PPTX 的可编辑对象，运行可编辑性规范化脚本并完成结构校验。
8. 从最终 PPTX 渲染预览，复核溢出、遮挡、对齐和可读性，确认所有自动换行文本也使用 `150%` 行距。

## 命令入口

以下命令从 workspace 根目录运行。

检查命令行依赖：

```powershell
python skills/create-single-page-tech-report/verify_dependencies.py
```

校验最终 PPTX：

把下方 `<run-id>` 替换为本次已有工作根目录的名称，或将 `$reportPath` 改为真实 PPTX 路径。路径放在引号中，以兼容空格及 PowerShell 的特殊字符。

```powershell
$reportPath = '.tmp/runs/<run-id>/create-single-page-tech-report/report.pptx'
python skills/create-single-page-tech-report/scripts/normalize_groupability.py $reportPath

python skills/create-single-page-tech-report/scripts/validate_single_page_report.py $reportPath
```

`normalize_groupability.py` 默认原子更新输入文件：删除阻碍选择、移动、缩放、组合和文本编辑的活动锁，并删除与段落默认显式 RGB 色值完全重复的 run 级颜色覆盖；真正的混色强调和与常规编辑无关的锁会保留。它不解析主题色或跨层样式继承；详见[依赖说明](./dependencies.md#产物校验覆盖)。需要保留原文件时使用 `--output <new-file.pptx>`。

## 输出

```text
.tmp/runs/<run-id>/create-single-page-tech-report/
|-- report.pptx
|-- preview.png
`-- validation.txt
```

预览文件名可以随渲染工具变化，但最终结果必须包含可编辑 `.pptx`、至少一张页面预览和校验结果摘要。只有用户明确要求时，才把正式结果复制到指定的可追踪目录。

## 完成标准

- 严格一页，无动画。保留底稿或标准宽屏尺寸。
- 主标题在上横线以上。概览、图表、洞察、来源和脚注均在上横线以下、左右与底部参考线以内。中竖线仅辅助对齐。放映时不显示参考线。
- 普通 slide 对象可选择、移动、缩放和组合；文本可直接编辑并可整框统一改色。
- 同一文本框的统一颜色不重复写入每个 run；run 级颜色只用于真正的局部强调。
- 所有多行文本均显式使用 `150%` 行距，包括自动换行、手动换行和多个段落。
- 标题直接总结事件，概览条可独立说明事实。
- 技术论文按问题、方法、效果组织并给出量化证据边界。
- 字体、字号、颜色和图表符合 `SKILL.md`；无溢出、遮挡或不自然换行。
- 底部洞察启示包含结论与建议，可选行动项。
- 独立中文文案审校完成，主 Agent 已核对证据并处理审校意见。审校无法完成时，产物标为草稿并说明原因。
- 自动校验通过，最终 PPTX 已渲染并完成人工复核。
