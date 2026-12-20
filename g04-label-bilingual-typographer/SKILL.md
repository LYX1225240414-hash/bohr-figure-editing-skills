---
name: figure-label-typography-bilingual
description: Guide an AI agent to correct text labels, symbols and units in a scientific figure and typeset the requested language version (Chinese, English or bilingual) using the exact strings given in the case, without disturbing the underlying graphics. Use when a case provides a figure with label errors plus a correct label list / bilingual table and a target language.
---

# G04 文字修正与中英双语排版

本 Skill 指导 AI 调用生图/图像编辑模型，按输入给出的**正确文字**与**中英对照表**修正图中的标签、科学符号和单位写法，并把标签排清楚（换行、字号、位置、间距）；**目标语言版本严格按输入要求**（中文 / 英文 / 双语之一，不多做不乱加），除目标文字标签外的图形、颜色、箭头与逻辑关系保持原样。

## 1. 输入、工作目录与产物

- 运行时输入：`/input/case.json`、`task.md`，以及原图、错误标签信息、正确文字 / 中英对照表、目标语言版本、允许修改范围（如有）。路径以 case 与 `environment/resources.yaml` 为准。
- 工作目录：`/app/work`；结果目录：`/app/output`。
- 产物（写入 `/app/output/`）：
  1. **更新文字后的图片**（仅 case 要求的语言版本；沿用原图名加后缀，如 `<原图名>_<lang>.<ext>`）。
  2. `label_check.csv`：标签核对表——`label_id,location,original_text,expected_text,language,observed_text,status,note`；`status` 取 `ok / fixed / missing / mismatch`。
  3. `typography_spec.md`（或 `.json`）：字号层级、换行规则、对齐锚点、行距、双语排布方式、最小字号与边距。
  4. `change_log.md`：逐条修改（原文字 → 新文字、位置、依据）。
  5. `qa_check.md`：按 §5 逐项检查结果。
  6. `result.json`：`case_id` 与 case 的 `output_contract` 规定的**全部字段**。

## 2. 执行步骤

### 第 1 步 建标签真值表（Label truth table）
1. 读 `/input/case.json`。字段名可能不同：标签列表/对照表 `labels` / `label_table` / `texts` / `glossary` / `terms` / `translations` / `replacements`；目标语言 `language` / `target_language` / `lang` / `version`（如 zh / en / bilingual / 中英双语）；原图 `figure` / `image`。
2. 逐行抄出：标签 id、位置（对象/区域）、原文、正确文字、英文、中文、备注（符号/单位/大小写）。**正确文字只能来自输入**；输入没给的中文或英文译法不得自造，标记 `missing_translation` 并 omit 或保留原语言（按 case 规定）。
3. 核对科学符号与单位写法：微符号（µ vs u）、摄氏度（°C 而非 ℃ 混用）、上下标、斜体基因名、单位间空隙（如 37 °C、12.4 nM）、千分位、百分号。以输入给定写法为准，输入未涉及的只记不改。
4. 可运行骨架脚本：
   `python3 /skills/weekly-skill/scripts/plan_edit.py --case /input/case.json --out /app/work/plan --kind label_typography`
   （输出 `edit_plan.json` / `prompt_pack.md` / `result.json` 骨架；抽不全时手工补全。）

### 第 2 步 排版规范（Typography spec）
1. 目标语言：按 case 逐字执行——只要中文就不加英文，只要英文就不留中文（原图其它非标签内容不受影响），要双语才排双语；双语顺序（如中文在上英文在下、或斜线分隔）以 case 为准，未指定时采用"中文在上、英文在下，同行居中对齐"并记入 spec。
2. 换行：优先在空格、斜杠、括号前、单位之前换行；**不得拆开"数字+单位"**（如 12.4 nM 不拆）；连续长标签最多 2 行（case 另有规定从其规定），超出则先降字号至可读下限再考虑换行或加宽行距。
3. 字号层级：主标签 > 次标签 > 刻度/注释；缩小后不小于同图刻度的可读下限；同一类标签在全图保持一致字号。
4. 位置与间距：文字锚定在原对象旁（不漂移到别的对象）；与图形/箭头/相邻标签保持 ≥ 文字高度 0.5 倍的间距；不在对象上覆盖关键图形。
5. 把上述规则写进 `typography_spec.md`，后续生成和校验都引用同一份。

### 第 3 步 调用生图 / 图像编辑工具
1. 先看本环境可用的生图/编辑工具（`environment/resources.yaml`、工具列表）。优先**局部文字重绘 / inpainting**：只重绘标签区域，其余像素不动。
2. 提示词以 `prompt_pack.md` 为骨架，必含：
   - `CHANGE`：逐条给出 `原字符串 → 新字符串`（用引号逐字给出，含空格/符号/上下标），并指明位置；
   - `LANGUAGE`：目标语言版本（如"仅英文""中英双语：中文在上、英文在下"）；
   - `KEEP`：除列出的标签外，其余一切文字逐字不变；图形、颜色、坐标轴、箭头、图例位置与含义不变；
   - `AVOID`：不改写非目标文字，不增删对象，不改变字体风格（除非为排版需要且全图一致），不裁掉标注。
3. 若工具只支持整图重绘，务必给出原图参照并强调"只改文字"，再按第 4 步核对非目标区是否被动过。
4. 只用 case 要求的语言版本；不要"顺手"生成另一种语言。

### 第 4 步 校验与回退（最多重试 2 次）
逐项写入 `qa_check.md`：
1. **逐标签**：每个标签的最终文字与真值表逐字符一致（含大小写、空格、符号、上下标格式）；写入 `label_check.csv` 的 `observed_text`/`status`。
2. **语言版本**：输出图片的语言与 case 一致（不能多也不能少）。
3. **排版**：无文字重叠、无被图形/箭头遮挡、无裁切；同一类标签字号一致；换行未拆开数字与单位。
4. **非目标不动**：除此之外的图形结构、颜色、箭头方向、其它文字保持原样。
5. **可直接使用**：文字清晰可读，无残影/糊字/拼接痕。
任一项 ✗ → 写成新的硬约束重试；仍失败则如实记 `FAILED` 与原因，写入 `result.json.uncertainties`。

### 第 5 步 落盘与结果
1. 写出第 1 节全部产物到 `/app/output/`。
2. `result.json`：含 `case_id` 与 case 的 `output_contract` 全部字段（逐字同名）；值填实际产物路径/摘要；确实缺项置 `null` 并在 `uncertainties` 写明。状态：`ok` / `partial`。

## 3. 规则与红线
- **文字以输入为准**：正确标签逐字符照抄，不自行翻译、不改写拼写、不补造术语。
- **语言版本严格**：只要一个语言就不给两个；要双语就两语都完整。
- **不动图形**：除目标标签外，图形、颜色、箭头、坐标轴、图例保持不变。
- **不编造核对**：没做的检查写 `not_run`，失败写 `FAILED`。

## 4. 最小示例（合成样例）
- `example/public-task/G04/case.json`：一张带 4 个错误标签的示意图 + 中英对照真值表 + 目标语言"中英双语"，另含单位/符号修正项。
- `example/outputs/`：脚本生成的 `edit_plan.json`（轮次、标签真值表、保护项）、`prompt_pack.md`（CHANGE/LANGUAGE/KEEP/AVOID 段）、`result.json` 骨架（含 output_contract 字段占位）。不含生图产物。

## 5. 已知局限
- 依赖运行环境的生图/编辑工具；无工具时只能给出规程与骨架，产物置 `null` 并记 `uncertainties`。
- 不内置 OCR；标签原文需从 case 文本或读图得到，读图工具不可用时标 `unverified`。
- 不负责对象重绘/材质替换（属 G03）或整套系列图风格统一（属 G01）。
