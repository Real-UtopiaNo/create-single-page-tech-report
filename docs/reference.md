# 能力展示

把论文、技术发布材料、访谈、提纲或已有文案做成一页可编辑的中文 PowerPoint。读者可以沿图追踪同一个对象，看到问题出在哪里、方案改变了哪一步，再用证据判断改动的效果。

## 典型页面结构

红色主标题用一句话概括事件或发现，浅灰概览条交代背景与结果。正文按“问题 → 方法 → 效果”安排读图顺序。比较两条路径时可以并列展示，复杂机制可以用一张跨栏主图展开。页底“洞察启示”给出面向研究者或技术决策者的判断和建议。

## 能力点

| 要讲清的内容 | 在 PowerPoint 中如何呈现 |
| --- | --- |
| 原图中的关键步骤 | 保留清晰的来源原图、比例、图例和图号，用可编辑中文标出关键路径。原图可独立移动。 |
| 流程、分支或选择规则 | 按选定的设计稿重绘，用可编辑的矢量形状、连线和文字保留分支方向、相对尺度与高亮。 |
| 方案差距与代价 | 同单位、同口径的数据用统一尺度比较。自制常规数据图使用带内嵌数据的原生图表，逐项核算使用原生表格。 |
| 结果的适用范围 | 在图旁标明条件、基线和出处，区分实测、估算、目标和作者主张。讲者备注保留来源定位和补充说明。 |

## 真实交付示例

以下两份历史案例来自 2026 年 10 月 16 日的 CCN 快报，已获准公开。PPTX、预览、来源说明和校验摘要均按当时的交付记录保留，仅供查阅。新稿根据本次材料独立选图和构图，制作与验收遵循[当前使用方式](./usage.md)。

### 三星 NIS：用三张官方原图解释工业试点

![三星 NIS 单页技术快报：平台机制、船厂机器人和石化巡检三栏原图](./showcase/20261016/samsung-nis/preview.png)

[下载可编辑 PPTX](./showcase/20261016/samsung-nis/report.pptx) · [打开完整预览](/skill-static/create-single-page-tech-report/showcase/20261016/samsung-nis/preview.png) · [来源与证据边界](./showcase/20261016/samsung-nis/source.md) · [校验摘要](./showcase/20261016/samsung-nis/validation.md)

这份事件快报把 NIS 平台架构、KT 船厂试点和 SK Telecom 石化巡检并列展示，复用三张三星官方原图；标题、概览、技术解释和底部洞察保留为原生可编辑对象。它明确区分计划与实测：公告安排 2026 年 10 月启动试点，未提供试点量化收益；低时延、高可靠与稳定吞吐量是业务需求。

来源为 [Samsung Global Newsroom 公告](https://news.samsung.com/global/samsung-at-the-forefront-of-koreas-ai-ran-projects-with-kt-and-sk-telecom) 与 [Samsung Networks 的 NIS 架构介绍](https://www.samsung.com/global/business/networks/insights/blog/0211-where-network-infrastructure-evolves-into-enterprise-edge-ai-platform-samsung-network-in-a-server/)。

### Apple Minions：用论文架构原图串联问题、方法与效果

![Apple Minions 单页技术洞察：闲置 Mac 推理资源池、原始架构图和排队等待证据边界](./showcase/20261016/apple-minions/preview.png)

[下载可编辑 PPTX](./showcase/20261016/apple-minions/report.pptx) · [打开完整预览](/skill-static/create-single-page-tech-report/showcase/20261016/apple-minions/preview.png) · [来源与证据边界](./showcase/20261016/apple-minions/source.md) · [校验摘要](./showcase/20261016/apple-minions/validation.md)

这份论文洞察采用“问题 → 方法 → 效果”，以论文 Figure 1 作为方法区视觉锚点，并用可编辑文字解释任务拉取和故障回收。效果只表达部分内部作业的排队等待由超过 10 小时变为数分钟，没有把运行观察扩展为单次推理加速或标准化吞吐测试，也没有把无需新增 GPU 采购写成零总成本。

来源为 [Minions 论文 arXiv:2610.12970v1](https://arxiv.org/html/2610.12970v1)，对应 §2–4、Figure 1 和 Table 1。

历史交付的可编辑性与视觉检查范围详见各例校验摘要。当前版本的[完成标准](./usage.md#完成标准)和[自动校验范围](./dependencies.md#产物校验覆盖)随本技能文档同步更新。

## 能力边界

- 仅制作或修订一页无动画的可编辑 PowerPoint。引用原图内的文字和颜色按原貌保留。
- 示意图只用于解释技术关系。材料缺少直接对照时，说明尚不能判断的部分，不补造数据或因果关系。
- 结构校验不能判断事实是否准确、图形能否讲清机制或每个对象能否方便地编辑。交付还需独立审校、中文定稿、放映检查和编辑实测。
