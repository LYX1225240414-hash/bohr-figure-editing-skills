---
name: series-figure-style-unifier
description: Guide an AI agent to unify a series of scientific figures with the given materials and a reference style, and to hand back a reusable style config and asset map. Use when a case supplies several related figures, available icons/materials and a style reference, and asks for consistent object drawing, palette, font and line weight without changing scientific content.
---

# G01 系列图的素材与风格统一

本 Skill 交给 AI 按步骤调用生图/图像编辑模型，把**一组**科研插图统一到同一套素材与样式，并留下**可继续复用**的样式配置与素材对应关系。所有科学内容（对象、关系、文字、数值、图例含义）不得改变。

## 1. 输入、工作目录与产物

- 运行时输入：`/input/case.json`、`task.md`，以及 case 指向的原图、可用素材、样式参考图（路径以 case 与 `environment/resources.yaml` 为准）。
- 工作目录：`/app/work`；结果目录：`/app/output`。
- 产物（写入 `/app/output/`）：
  1. **统一后的系列图稿**：每张图一个文件，沿用 case 规定的命名/格式；若未规定，用 `<原图名>_unified.<ext>`。
  2. `style_config.json`：可复用样式配置——画布与边距、调色板（角色 → 固定 HEX）、字体族与字号层级、线宽、圆角/描边、图标画法、对象间距、图例样式。
  3. `asset_map.json`：素材 → 对象的对应关系（素材文件、对象含义、用在哪些图的哪个对象、来源是否来自 case）。
  4. `before_after.md`：逐图前后对照（改了什么、依据哪条样式规则）。
  5. `change_log.md`：逐条改动（图、对象、旧画法/旧颜色/旧字体 → 新样式、依据）。
  6. `qa_check.md`：按 §5 清单逐项检查结果。
  7. `result.json`：`case_id` 与 case 的 `output_contract` 规定的**全部字段**（字段名逐字一致）。

## 2. 执行步骤（顺序不可省，每步留痕）

### 第 1 步 清点（Inventory）
1. 读 `/input/case.json`。字段名可能不同：系列图列表（`series_figures` / `figures` / `series`）、可用素材（`materials` / `assets`）、样式参考（`style_reference` / `style` / `palette` / `font`）、修改轮次（`rounds` / `edits` / `steps`）。把原文逐项抄进 `/app/work/inventory.json`，不要改写数字与名称。
2. 逐图列出每个可见对象（节点、图标、箭头、连线、坐标轴、图例、文字标签）：当前画法、颜色、字体、线宽、所属科学含义。
3. 若无法直接读图（工具不可用），在 `inventory.json` 对应项标 `unverified`，不得凭印象编造。
4. 生成差异表 `/app/work/style_gaps.csv`：`figure,object,current,target,rule_source`。

### 第 2 步 定风格规范（Style lock）
1. 从样式参考/素材提取 `style_config.json`：调色板按**角色**（如主对象、次对象、强调、背景、轴线）固定 HEX；字体族与字号层级（主标签 / 次标签 / 刻度）；线宽；图标统一画法（轮廓、填充、比例、描边）；留白与对齐规则。
2. 参考图只给出视觉样例时，可写初值，但必须在 `style_config.json` 的 `source` 注明 `estimated_from_reference`，不得声称"官方规范"。
3. 一旦确定即锁定：后续所有图都必须引用这一份，不允许逐图漂移。

### 第 3 步 每张图的编辑计划
1. 逐图写"只改样式、不改科学内容"的修改清单：哪些对象换成指定素材画法、哪些颜色/字体/线宽/字号对齐 `style_config`。
2. 写保护项：对象数量与相对关系、全部文字与数值（逐字）、坐标轴刻度与单位、图例含义、箭头方向、子图排布。
3. 可运行辅助脚本生成骨架（不代替生图）：
   `python3 /skills/weekly-skill/scripts/plan_edit.py --case /input/case.json --out /app/work/plan --kind series_style`
   输出 `edit_plan.json`、`prompt_pack.md` 与 `result.json` 骨架；若 case 字段特殊导致抽不全，手工补全。

### 第 4 步 调用生图 / 图像编辑工具
1. 先看本环境有哪些生图/编辑工具（`environment/resources.yaml`、工具列表、任务说明）。优先**图像编辑 / inpainting**：能传底图、参考图、mask/区域就一定要传。
2. 每次调用的提示词以 `prompt_pack.md` 为骨架，必含四段：
   - `CHANGE`：本轮只改哪些对象（点名对象与位置）；
   - `STYLE LOCK`：必须使用的颜色 HEX、字体族/字号层级、线宽、图标画法（来自 `style_config.json`）；
   - `KEEP`：其余对象、全部文字（逐字给出标签原文）、箭头方向、图例、背景、画布比例保持不变；
   - `AVOID`：不新增/删除对象，不改写任何科学内容或标签，不裁掉标注。
3. 只支持文生图时：用足约束（画布比例、坐标系、每个标签原文、对象画法描述、配色 HEX、禁止项），并先重述原图内容；仍可能漂移，按第 5 步校验与重试。
4. 同一对象在不同图中必须用**同一段描述与同一素材**，这是跨图一致性的前提；不得一图一个说法。
5. 不要对同一轮无意义地多次重采样；每次重试必须对应一条具体失败项（见第 5 步）。

### 第 5 步 校验与回退（最多重试 2 次/图）
逐图逐项核对并写入 `qa_check.md`（每项 ✓ / ✗ + 依据）：
1. 目标对象是否换成 case 指定素材/画法，颜色是否等于 `style_config` 的 HEX；
2. 系列图之间同类对象的画法、配色、字体、线宽是否一致（列出跨图对照表）；
3. 所有保护文字是否逐字一致（含数字、单位、大小写、上下标）；
4. 对象数量、关系、箭头方向、坐标轴、图例是否与底图一致；
5. 是否出现多余对象、缺失标签、文字遮挡、裁切。
任一项 ✗ → 把失败项写成新的 `KEEP` 硬约束后重试；两次仍失败则在 `qa_check.md` 记 `FAILED` 与原因，并如实写入 `result.json.uncertainties`。

### 第 6 步 落盘与结果
1. 写出第 1 节列出的全部文件到 `/app/output/`，图稿用真实生成的文件（不得用占位图或以文字冒充图片）。
2. `result.json` 必须包含 `case_id`（取 case 的 `case_id`/`id`）以及 case 的 `output_contract` 中的**全部字段**，字段名逐字一致；值填实际产物的文件名/内容摘要。某字段确实无法产出时置 `null`，并在 `uncertainties` 写明原因。
3. 状态字段如实填写：全部完成 `ok`；缺工具/部分图未完成 `partial`；case 不可读 `partial` 并写明 `issue_code`。

## 3. 规则与红线
- **科学内容不动**：不修改数值、单位、标签原文、关系、图例含义、坐标范围。
- **不增不删**：不得新增或删除对象、标签、子图、坐标轴；除 case 明确要求外不得重排版面或裁边。
- **素材只用给定的**：只用 case 提供的素材；引用外部素材必须注明来源并列为限制。
- **素材对应可复用**：`asset_map.json` 要能让下一次新增图稿时直接沿用（每个素材→对象→用法一一可查）。
- **不编造验证**：未做的检查写 `not_run`，失败写 `FAILED`；不得写"已通过像素级比对"之类没做过的话。

## 4. 最小示例（合成样例，非真实测试数据）
- `example/public-task/G01/case.json`：3 张系列图 + 2 个图标素材 + 样式参考（4 色调色板、Arial 8/10/12pt、线宽 1.0），2 轮统一要求。
- `example/outputs/`：运行 `plan_edit.py --kind series_style` 得到的 `edit_plan.json`（2 轮、目标/保护项、3 条必须逐字保留的标签）、`prompt_pack.md`（每轮 CHANGE/STYLE LOCK/KEEP/AVOID）、`result.json` 骨架（含 3 个 output_contract 字段占位）。示例不含生图产物（生图由运行环境工具完成）。

## 5. 已知局限
- 实际改图质量取决于运行环境的生图/编辑工具；本包不附带图像模型，也不内含像素级对齐校验器（由 AI 读图核对并在 `qa_check.md` 留痕）。
- 只做位图层面的样式统一，不负责把位图重建为可编辑矢量，也不做数据重分析。
- 若 case 未给出具体色值/字号，只能由参考图估计，结果存在偏差风险，会记入 `uncertainties`。
