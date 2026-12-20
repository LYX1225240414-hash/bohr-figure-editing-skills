# SUBMISSION — G03 局部修改与连续版本保护

## 好任务

**面向的对象与场景**：科研插图需要**只改一个对象**的局部属性（颜色、材质、形状、素材替换），其他区域不能动；而且往往连续改多轮——第一轮确认后的结果，第二轮、第三轮必须原样继承，不能因为底图选错把前面的改动弄丢。

**典型输入与期望产出**：输入是原图与版本标识、每轮基于哪一版底图、目标对象/区域、修改内容、保护范围（必要时替换素材）；期望产出是每轮修改后的图稿、前后对照、逐轮 `change_log.json` 与可追溯的 `version_chain.json`。

**明确不处理**：不重新生成整张图，不改无关对象，不改文字标签；不凭空补出原图<|place_holder_mm_span_0442|>测看不到的细节。

**为什么值得做**：整图重绘会把不该动的背景、文字一起改掉；多轮修改时误用其它版本会覆盖已确认结果，返工时很难追溯。把「版本链 + 版本绑定 + 保护范围 + 继承检查」写进规程，才能连续多轮仍然可核实。

## 好作品

- **入口 `SKILL.md`**：四步——版本账本（version_id / parent / 文件 / 是否确认，**底图版本一律按输入原文**，无明确说明时不擅自选最新版）→ 每轮编辑规格（base、target、change、protect、inherit）→ 调用局部重绘/inpainting（提示词五段：BASE VERSION / CHANGE / PROTECT / INHERIT / AVOID）→ 每轮核对（目标落实、区域外未动、继承前轮确认修改、文字关系不变、版本正确）与最多 2 次回退。
- **`scripts/plan_edit.py`**：容错读 `case.json`，输出 `edit_plan.json`（每轮 base_version、targets、protected）、`prompt_pack.md`（逐轮 BASE VERSION 段）、`result.json` 骨架（镜像 `output_contract` 字段）。
- **红线**：不以"最新版"替代指定底图；保护范围外不改；发现与已确认修改冲突时停下报告而不是擅自合并；未做的像素比对写 `not_run`。

## 好效果

**实际做过的验证（合成样例）**：
- `example/public-task/G03/case.json`：v0 原图 + 3 轮修改（改对象 A 颜色 → 基于 v1 改对象 B 形状并保护 A 新色 → 基于 v2 替换对象 C 素材并保护 A/B），脚本输出 `edit_plan.json`（3 轮 base_version v0/v1/v2、目标与保护项）、`prompt_pack.md`、`result.json` 骨架（3 个 output_contract 字段占位）；两次运行逐字节一致。
- 异常路径：坏 JSON / 缺 case → `status=partial` + `issue`，rc=0。

**未验证 / 局限**：本机没有生图/图像编辑工具，**未实际生成修改后的图稿**，不声称已验证"区域外像素一致"；实际保真取决于环境里的 inpainting/编辑能力。包内不含像素级差异检测器（由 AI 读图核对并在 `qa_check.md` 留痕）。
