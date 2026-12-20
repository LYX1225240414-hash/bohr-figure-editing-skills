# G02 合成样例

- `public-task/G02/case.json`：作者自造的合成案例（非官方测试数据），用于验证 `scripts/plan_edit.py` 的抽取/骨架生成/确定性。
- `outputs/`：`plan_edit.py --case public-task/G02/case.json --out outputs --kind ...` 的实际输出（`edit_plan.json`、`prompt_pack.md`、`result.json` 骨架）。
- 样例不含生图产物：本任务由运行环境的图像生成/编辑工具完成，`result.json` 中的 output_contract 字段需在真实生成后填值。
