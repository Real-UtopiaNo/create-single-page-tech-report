# 单页技术汇报前测

用实验 27「SOL 读图复测」的六份原始输入检验当前 `create-single-page-tech-report`。前三题只有文字，后三题带论文正文和图表。目标是在一页可编辑的 PowerPoint 上，让首次接触这项工作的读者看懂问题、沿图讲清变化，并判断证据支持什么结论。

| 原题 | 用例与任务 | 输入 | 原图数 | 正文或附录关联数 |
| --- | --- | --- | ---: | ---: |
| P1 | [padoc](padoc/prompt.md) · PaDoc | [新闻 3](padoc/sources/padoc/final/) | 0 | — |
| P2 | [openmle](openmle/prompt.md) · OpenMLE | [新闻 4](openmle/sources/openmle/final/) | 0 | — |
| P3 | [xpeng](xpeng/prompt.md) · 小鹏智驾 | [访谈 5](xpeng/sources/xpeng/final/) | 0 | — |
| P4 | [dflash](dflash/prompt.md) · DFlash | [论文解析包](dflash/sources/dflash/final/) | 18 | 15 |
| P5 | [flashattention-4](flashattention-4/prompt.md) · FlashAttention-4 | [论文解析包](flashattention-4/sources/flashattention-4/final/) | 12 | 10 |
| P6 | [skillsbench](skillsbench/prompt.md) · SkillsBench | [论文解析包](skillsbench/sources/skillsbench/final/) | 39 | 18 |

## 检查输入

在工作区根目录运行以下命令。第一条校验全部六题，第二条只校验指定题目的素材。脚本只用 Python 标准库，离线执行。通过仅表示输入完整。

```powershell
python skills/create-single-page-tech-report/forward-tests/check_fixtures.py
python skills/create-single-page-tech-report/forward-tests/check_fixtures.py dflash
```

[用例清单](cases.json)列出原文标题、来源和输入指纹。每题只读 `sources/<case-id>/final/`，三个文本文件保留原文件名、UTF-8 和 CRLF。论文使用 TEI XML 和配套 PNG，与同名 HTML 前测解析包逐文件一致。原 PDF 的版本、页数和哈希沿用相应来源记录，离线检查针对随附文件。无需其他 Skill、历史实验目录或解析服务。若 PNG 仍为指针，在本子仓根目录运行 `git lfs pull` 再检查。

`fixture_sha256` 的计算方式为按相对于 `final/` 的正斜杠路径升序排列，对每个文件依次写入路径的 UTF-8 字节、一个零字节和该文件 SHA-256 的 32 个原始字节，计算整体 SHA-256。核对失败先定位差异，保留原始输入。每题的 `prompt.md` 只写交付需求，评审标准单独保存。

## 运行一次前测

1. 明确六题全跑或指定用例，校验对应输入。为每题分配 `<run-root>/create-single-page-tech-report/forward-tests/<case-id>/`。同一工作根内重跑依次用 `<case-id>-02`、`<case-id>-03`。每次委派传工作区、同一工作根、各自独占输出目录的绝对路径。用例之间不共享草稿或对话。
2. 每题用 `fork_turns: "none"` 新建一位作者。只交接本题任务、原始输入目录、当前 [SKILL.md](../SKILL.md) 和运行所需路径。历史稿、其他题目、评审规则和答案均留在交接之外。作者依照 Skill 独立选题、构图和制作，依次委派技术初审及中文终审，保留审校和编辑实测记录。在 `author/final/` 交付 `report.pptx`、`P1.png` 和 `validation.md`。
3. 固定成品，记录哈希。在副本上做编辑测试。对原始提交运行 `python skills/create-single-page-tech-report/scripts/validate_single_page_report.py <成品路径>`，重开放映并核对预览。保留首次结果，修订另开一轮。
4. 按[独立评审](judge.md)另起两位互不继承上下文的评审，分别做技术审核与技术决策者盲读。两人都不能兼任本题作者、初审或中文终审。技术审核先记下原文依据。盲读只提供实际放映图和盲读任务。两人各自完成记录后再汇总。
5. 编排者在本题目录写 `run.md` 和 `judgment.md`。前者记录用例 ID、输入及 Skill 版本或指纹、提示与材料路径、环境、实际工具、产物入口、校验命令和阻塞。后者汇总两份独立评审、定位证据和逐项结论。跨轮次比较保留原稿和独立记录，同题不同轮的成品不得拼成一份受测稿。

正常制稿时无需加载此目录。测试产物只保存在当次工作根，勿写回本目录。
