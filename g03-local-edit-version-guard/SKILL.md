---
name: localized-figure-edit-version-guard
description: Guide an AI agent to make localized edits to scientific figures (colour, material, shape or asset replacement of a named object) while locking the base version and protecting everything outside the target, and to chain multiple rounds without losing earlier confirmed edits. Use when a case gives a base figure/version, a target object or region, an edit instruction and a protected scope.
---

# G03 局部修改与连续版本保护

本 Skill 指导 AI 调用生图/图像编辑模型，**只改图中指定的对象或区域**，其余区域保持原样，并且在多轮连续修改中**严格基于指定底图版本**、继承此前已确认的修改。所有"改哪里、怎么改、哪些不能动、基于哪一版"均以输入为准。

## 1. 输入、工作目录与产物

- 运行时输入：`/input/case.json`、`task.md`，以及原图、目标对象/区域说明、修改说明、保护范围、指定的底图版本、替换素材（如有）。路径以 case 与 `environment/resources.yaml` 为准。
- 工作目录：`/app/work`；结果目录：`/app/output`。
- 产物（写入 `/app/output/`）：
  1. **每轮修改后的图片**（按 case 指定的文件名；未指定则 `round<n>_edited.<ext>`；若 case 只要最终稿，则给最终稿并保留中间版本于 `/app/work/versions/`）。
  2. `before_after.md`：每轮修改前后对照（目标区域局部图或文字描述 + 改动摘要）。
  3. `change_log.json`：逐轮改动记录，字段：`round`（轮次）、`base_version`（本轮依据的底图版本，写输入里给出的版本标识/文件名）、`new_version`（本轮产物版本标识）、`target`（修改对象/区域）、`change`（改了什么）、`protected`（本轮保护范围）、`inherited_from_base`（继承自底图的已确认修改列表）、`verification`（校验结果摘要）、`status`（`ok`/`failed`）。
  4. `version_chain.json`: `versions` 列表（version_id, parent, file, confirmed, change_summary），以及 `active_base`（输入要求下一轮应基于哪一版）。
  5. `qa_check.md`：按 §5 逐项检查结果。
  6. `result.json`：`case_id` 与 case 的 `output_contract` 规定的**全部字段**。

## 2. 执行步骤

### 第 1 步 建版本账本（Version ledger）
1. 读 `/input/case.json`。字段名可能不同：底图版本 `base_version` / `base` / `base_figure` / `from_version` / `parent`；轮次列表 `rounds` / `edits` / `steps`；目标 `target` / `targets` / `region` / `bbox` / `mask`；修改 `change` / `instruction` / `modification`；保护 `protected` / `protect` / `keep` / `invariants`；已确认修改 `confirmed` / `previous_edits` / `inherited`。
2. 把输入给出的每个版本（原图 v0、各轮产物）逐个登记到 `version_chain.json`：`version_id`、`parent`、来源文件、是否已确认。**版本标识一律按输入原文**，不改写、不重排。
3. 若输入对某一轮没有明说底图，只在它确实写了"沿用上一轮/最新版"时才用上一轮；否则标为 `unresolved_base` 并在 uncertainties 记一条，不要自作主张挑"看起来最新"的图。

### 第 2 步 每轮编辑规格（Edit spec）
1. 逐轮写清：基于哪一版、改哪个对象/区域的什么属性（颜色 / 材质 / 形状 / 素材替换）、保护哪些内容（其余对象、背景、全部文字标签、坐标轴、图例、箭头方向）、必须继承的此前确认修改。
2. 保护范围能量化就量化（bbox/polygon/区域名）；不能量化就列为文字清单并原样写进提示词。
3. 可运行骨架脚本：
   `python3 /skills/weekly-skill/scripts/plan_edit.py --case /input/case.json --out /app/work/plan --kind local_version_edit`
   （输出 `edit_plan.json` / `prompt_pack.md` / `result.json` 骨架；抽不全时手工补全。）

### 第 3 步 调用生图 / 图像编辑工具（逐轮）
1. 先看本环境可用的生图/编辑工具（`environment/resources.yaml`、工具列表）。**优先局部重绘 / inpainting**：传入本轮指定的底图、目标区域 mask 或坐标框、替换素材。
2. 提示词以 `prompt_pack.md` 为骨架，必含：
   - `BASE VERSION`：本轮使用的底图文件名/版本号（必须是第 1 步确定的那一版）；
   - `CHANGE`：只改目标对象/区域的哪一点（颜色写 HEX、材质/形状/替换素材写素材名）；
   - `PROTECT`：保护范围 + "目标区域外所有像素保持与底图一致，所有文字标签逐字不变，不重绘背景"；
   - `INHERIT`：列出底图上已有的、此前确认的修改（防止被改回）；
   - `AVOID`：不改无关对象，不改文字，不新增/删除对象，不裁切画布。
3. 若工具只能整图重绘：先说明"只改局部、其余保持"并在校验阶段重点检查区域外改动；**同一对象不要在非目标轮次顺带重绘**。
4. 每轮产物另存为新版本文件（不要覆盖底图），并登记 `parent` 与 `round`。

### 第 4 步 校验与回退（每轮，最多重试 2 次）
逐项写入 `qa_check.md`：
1. **目标**：目标对象的颜色/材质/形状/素材是否按本轮要求落实（逐项对照输入字面）；
2. **区域外保持不变**：保护范围外无非预期改动；如能读取像素，可估算区域外差异并记录（写方法，不虚报数值）；
3. **继承**：底图上此前确认的修改在本轮之后仍存在（逐条核对）；
4. **文字与关系**：所有标签逐字不变、箭头方向/对象关系不变；
5. **版本正确**：确实以指定底图为输入，而非误用其它版本。
任一项 ✗ → 以失败项作为新硬约束重试；两次仍失败则记 `FAILED`、写入 `change_log.json` 的 `status=failed` 并说明原因。

### 第 5 步 落盘与结果
1. 写出第 1 节全部产物到 `/app/output/`。
2. `result.json`：含 `case_id` 与 case 的 `output_contract` 全部字段（逐字同名）；值填实际产物路径/内容摘要；确实缺项置 `null` 并在 `uncertainties` 写明。状态：`ok` / `partial`。

## 3. 规则与红线
- **严格按指定版本起稿**：绝不以"最新版"代替输入指定的底图；版本链可追溯。
- **保护范围外不改**：包括背景、非目标对象、文字、图例、坐标轴。
- **不丢前轮成果**：多轮修改必须继承已确认结果，发现冲突要停下报告，不得擅自回退或合并。
- **不捏造科学细节**：不得凭空补出原图没有的实验细节或把被遮住的部分"猜"成具体结构。
- **不编造校验**：没做的像素比对写 `not_run`。

## 4. 最小示例（合成样例）
- `example/public-task/G03/case.json`：v0 原图 + 3 轮修改（第 1 轮改对象 A 颜色；第 2 轮基于第 1 轮结果改对象 B 形状，保护 A 的新颜色；第 3 轮基于 v0 改另一对象的素材替换，保护 A/B 不受影响）。
- `example/outputs/`：脚本生成的 `edit_plan.json`（3 轮 + base_version + targets/protected）、`prompt_pack.md`（每轮 BASE VERSION/CHANGE/PROTECT/INHERIT/AVOID）、`result.json` 骨架。不含生图产物。

## 5. 已知局限
- 依赖运行环境的生图/编辑工具；无工具时只能给出规程与骨架并如实置 `null` + `uncertainties`。
- 不内含像素级差异检测器（由 AI 读图核对并在 `qa_check.md` 留痕）；若工具整图重绘，区域外保真度受限。
- 不负责纯文字校对/双语排版（属 G04）或整套图风格统一（属 G01）。
