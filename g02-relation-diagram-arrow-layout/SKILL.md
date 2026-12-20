---
name: relation-diagram-arrow-layout-fixer
description: Guide an AI agent to correct wrong or reversed arrows in an existing scientific relation diagram and reflow it to the requested layout (e.g. landscape to portrait), while keeping every node, label and relation given in the input. Use when a case provides a relation figure image plus the correct node/relation list, arrow directions and target layout.
---

# G02 关系图的箭头校正与版面重排

本 Skill 指导 AI 调用生图/图像编辑模型，修正已有关系图（流程图、框架图、机制示意图）中的错误连线与箭头方向，并按目标版面（横版/竖版）重排节点、连线与标签；**正确的节点与关系完全以输入为准**，不得自行发明或删改科学关系。

## 1. 输入、工作目录与产物

- 运行时输入：`/input/case.json`、`task.md`，以及原图、节点与关系清单、正确箭头方向与含义、目标版面要求、允许修改范围、替换素材（如有）。路径以 case 与 `environment/resources.yaml` 为准。
- 工作目录：`/app/work`；结果目录：`/app/output`。
- 产物（写入 `/app/output/`）：
  1. **修正并重排后的关系图图片**：按 case 规定的命名/格式；未规定则 `<原图名>_fixed.<ext>`。
  2. `relation_check.csv`：逐条关系核对表——`edge_id,source,target,direction,meaning,expected(direction),observed,status,note`。`status` 取 `ok / fixed / reversed_fixed / missing / mismatch`。
  3. `layout_plan.json`：节点清单、分层/分列、坐标或网格位置、画布方向与尺寸、字号与最小间距。
  4. `change_notes.md`：改了什么（哪条箭头从哪连到哪改成什么方向、哪些节点移动了）、为什么（引用输入中的正确关系）。
  5. `qa_check.md`：按 §5 逐项检查结果。
  6. `result.json`：`case_id` 与 case 的 `output_contract` 规定的**全部字段**。

## 2. 执行步骤

### 第 1 步 读输入并建"关系真值表"
1. 读 `/input/case.json`（字段名可能不同：原图 `figure` / `image`；节点 `nodes` / `node_list`；关系 `relations` / `edges` / `links` / `arrows`；目标版面 `target_layout` / `orientation` / `layout`（如 portrait/landscape/竖版/横版）；允许修改范围 `allowed_changes` / `scope`）。
2. 把输入里的**每个节点**（id、标签原文、类别/含义）与**每条关系**（源、目标、箭头方向、方向含义）逐字抄进 `/app/work/relation_truth.json`。方向按输入原文记录（如 A→B 表示"激活"，B—|A 表示"抑制"）；输入没写的，不得补造。
3. 若原图可见，逐条比对原图与真值表，标出：正确（ok）、连错对象（wrong_endpoint）、画反方向（reversed）、缺失（missing）、多余（extra）。写入 `relation_check.csv` 的 `expected` 列。
4. 可运行骨架脚本：
   `python3 /skills/weekly-skill/scripts/plan_edit.py --case /input/case.json --out /app/work/plan --kind relation_diagram`
   （输出 `edit_plan.json` / `prompt_pack.md` / `result.json` 骨架；抽不全时手工补全。）

### 第 2 步 版面规划（Layout plan）
1. 目标版面：按 case 指定（横版/竖版/指定宽高比/指定区域），不得擅自保持原方向。画布宽高与边距写入 `layout_plan.json`。
2. 分层：按关系的方向（源→目标）做分层/分列，使箭头总体自上而下（竖版）或自左而右（横版）；无环时优先 DAG 分层，有环时把回边单独走侧边通道。
3. 位置：每层内按输入节点顺序或最小交叉（重心法）排列；节点之间留出标签空间——最小间距 ≥ 该层最大标签高度 × 1.5，且不超出画布安全边距。
4. 连线：同层或跨层连线走直线或正交折线，避开节点与标签；线与线交叉最小化；箭头端点必须落在节点边界上。
5. 标签：所有节点标签、边标签（如"激活/抑制"）逐字保留，字号写进 layout_plan，重排后不得被裁切或遮挡。
6. 若输入给了替换素材（节点图标等），记录到 plan 并在调用生图时引用。

### 第 3 步 调用生图 / 图像编辑工具
1. 先看本环境可用的生图/编辑工具（`environment/resources.yaml`、工具列表）。优先图像编辑/inpainting：能传底图、mask、参考节点图就传。
2. 提示词以 `prompt_pack.md` 为骨架，必含：
   - `CHANGE`：逐条列出要修正的箭头（原图：X 连到 Y / 方向反了 → 改为 X→Y，方向含义），以及版式变换（横→竖）；
   - `LAYOUT`：画布方向/比例、分层顺序、节点位置（可由 `layout_plan.json` 生成文字描述）；
   - `KEEP`：所有节点与标签原文、每个节点的含义/类别、所有未在 CHANGE 中列出的关系及其方向、箭头含义（激活/抑制）不变；
   - `AVOID`：不增删节点/标签/关系，不把箭头连到别的对象，不删关系腾空间，不改标签文字。
3. 只支持文生图时，先用文字完整重述节点表和关系表，再要求按表绘制；漂移风险高，必须按第 4 步逐条核对。
4. 不得为了"看起来清楚"而合并、删除节点或关系；空间不够时优先缩小字号/加宽画布（在 case 允许范围内），其次才允许重新分布。

### 第 4 步 校验与回退（最多重试 2 次）
逐项写入 `qa_check.md`：
1. **端点数** : 图中节点数 = 输入节点数；每个节点标签逐字存在且无错字、无截断。
2. **每条关系**：方向与真值表一致（含箭头头端在目标一侧、抑制线端样式正确）；连接端点落在正确节点上；无多余连线。
3. **版面**：画布方向/宽高比符合目标；无节点/文字/连线相互遮挡；箭头不穿过无关节点；最小字号可读。
4. **可直接使用**：输出图片完整、无残影/拼接缝（局部修改处融合自然）。
任一项 ✗ → 把它写成新的硬约束重试；仍失败则如实记 `FAILED` 与原因，并在 `result.json.uncertainties` 写明。

### 第 5 步 落盘与结果
1. 输出图片 + `relation_check.csv` + `layout_plan.json` + `change_notes.md` + `qa_check.md` 到 `/app/output/`。
2. `result.json`：含 `case_id` 与 case 的 `output_contract` 全部字段（逐字同名）；值填实际产物路径/摘要；确实缺项置 `null` 并在 `uncertainties` 写明。状态：`ok` / `partial`。

## 3. 规则与红线
- **关系以输入为准**：不在输入里的关系不得添加；输入里有的不得删除或改义。
- **不得删内容腾空间**：不能删节点、标签、关系来避免遮挡；只能重排、换行、缩小到可读下限或按 case 扩大画布。
- **方向含义一致**：实线箭头/抑制线等样式必须与输入给的含义一致，不自行发明新符号。
- **不编造核对结果**：未检查项写 `not_run`，失败写 `FAILED`。

## 4. 最小示例（合成样例）
- `example/public-task/G02/case.json`：一张横版关系图 + 5 个节点、6 条正确关系（2 条画反、1 条连错）+ 目标竖版。
- `example/outputs/`：脚本生成的 `edit_plan.json`（节点/关系/保护项）、`prompt_pack.md`（每轮 CHANGE/LAYOUT/KEEP/AVOID）、`result.json` 骨架（含 output_contract 字段占位）。不含真实生图产物。

## 5. 已知局限
- 依赖运行环境的生图/编辑工具；没有工具时只能产出规程、真值表与骨架，产物置 `null` 并记 `uncertainties`。
- 自动分层/坐标估算基于输入关系；输入关系含环或语义省略时，布局可能需要人工微调。
- 只处理关系图，不负责配色风格统一（属 G01）或纯文字排版（属 G04）。
