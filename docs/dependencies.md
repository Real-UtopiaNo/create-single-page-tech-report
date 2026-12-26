# 依赖说明

该 skill 的命令行脚本只依赖 Python 标准库。实际交付需要 Agent Runtime 提供可编辑演示文稿生成和独立文案审校能力。

## 检查命令

从 workspace 根目录运行：

```powershell
python skills/create-single-page-tech-report/verify_dependencies.py
```

## 必需与可选依赖

| 类型 | 依赖 | 缺失时的影响 |
| --- | --- | --- |
| 必需 | Python 3.10+ | 无法运行依赖自检和 PPTX 结构校验。 |
| 必需运行能力 | 可创建、编辑和渲染 `.pptx` 的 presentation 工具 | 无法生成并视觉检查可编辑 PowerPoint。 |
| 必需运行能力 | 可启动无继承上下文子 Agent 的独立委派能力，以及审校子 Agent 可访问的 [固定版本 Humanizer-zh](https://github.com/op7418/Humanizer-zh/blob/f4518a8eab97b8bfebc66a89d34320a89bef6930/SKILL.md) | 无法完成独立中文文案审校，现有产物按草稿交付并说明原因。 |
| 可选运行能力 | ImageGen | 来源缺少相关原图时不能生成定制位图；可降级为可编辑基础图形。 |

不需要额外 Python 包、Node.js、浏览器服务或外部网络服务才能运行 `verify_dependencies.py`、`normalize_groupability.py` 和 `validate_single_page_report.py`。

## 自检实际覆盖

`verify_dependencies.py` 会检查当前 Python 版本，并明确报告 Python 包依赖为零。它不会扫描仓库文件，也不会尝试创建 PPTX。

运行前应由 Agent 确认 presentation 能力、独立委派能力以及审校子 Agent 对固定版本指南的访问。依赖自检脚本会提示 presentation 和 ImageGen 能力，但不探测这些工具、独立委派或指南可访问性。ImageGen 缺失只影响定制位图。

## 产物校验覆盖

`scripts/normalize_groupability.py` 使用 Python 标准库原子重写 PPTX，删除 slide 对象锁元素中值为 `1` 或 `true` 的 `noGrp`、`noMove`、`noResize`、`noSelect`、`noTextEdit`，并删除与段落默认色完全重复的 run 级颜色。它保留真正的混色强调、与常规编辑无关的锁，以及 master/layout 中的锁。

颜色清理与校验只识别段落 `pPr/defRPr` 和 run `rPr` 中显式的 `solidFill/srgbClr` RGB 色值；不解析主题色、跨层样式继承或视觉上等价的其他颜色表示。这些情况需人工检查整框改色体验。

`scripts/validate_single_page_report.py` 使用 Python 标准库读取 OOXML，检查：

- 文件是可读取的 PPTX ZIP 包。
- 必需的 PPTX 部件存在。
- 使用内置底稿或标准宽屏尺寸。
- 单页所用版式保留四条原生边界线。标题、正文、图片、连线、原生表格和图表的对象框符合底稿参考线。组合内的可见子对象换算到页面坐标检查。`--guides-only` 可单独检查多页稿的画布和指定页边界，允许标题区内的页眉文字和导航，不检查原生参考线是否保存。
- 演示文稿声明且实际包含恰好 1 个 slide XML。
- slide 中不存在 PowerPoint `timing` 动画节点。
- slide 对象中不存在会阻碍常规选择、移动、缩放、组合或文本编辑的活动锁。
- 文本中不存在与段落默认色重复、会覆盖整框改色的 run 级颜色。
- 显式换行或包含多个非空段落的文本框已在段落级显式设置 `150%` 行距。

它不会执行完整 OOXML schema 或 PowerPoint 兼容性验证，也不会实际打开 PPTX 或验证用户能否方便地编辑每个对象。它不检查独立文案审校是否完成，也不判断标题语义、事实准确性、字体选择、正文是否小于等于 13 pt、图表是否清晰、页面是否溢出或遮挡。主 Agent 根据审校子 Agent 的反馈确认审校状态，并结合 PPTX 和渲染预览人工复核内容与视觉效果，包括自动换行后的文本是否使用 `150%` 行距。

## 修复方向

- Python 版本不足：安装 Python 3.10 或更高版本，并确保 `python` 指向该解释器。
- 缺少 presentation 能力：改用提供 PowerPoint 创建和渲染工具的 Agent Runtime。
- 缺少独立委派能力或无法访问审校指南时，确认 Runtime 能否启动无继承上下文的子 Agent，以及子 Agent 能否读取固定版本。若仍无法完成审校，将产物标为草稿并报告原因。
- 缺少 ImageGen：使用原始来源图片或可编辑基础图形，并在交付说明中记录降级。
- 校验脚本报告页数或动画失败：删除额外页面或动画后重新导出 `.pptx` 并重跑校验。
- 使用底稿时保持原尺寸 `12196763 × 6858000 EMU`。从零建页也可用标准宽屏 `12192000 × 6858000 EMU`（96 DPI 下为 `1280 × 720 px`）。两种画布使用相同的磅值边界。
- 校验脚本报告编辑锁或冗余 run 颜色失败：先运行 `normalize_groupability.py`，再重新校验。
