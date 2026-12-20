# Prompt pack (generated from the case; fill any gaps before calling the image tool)

## Round 1
- CHANGE: 按 relation 真值表修正 pathway_landscape.png 中的箭头（画反或连错的端点改对，方向与含义以真值表为准），并把横版重排为竖版：节点与标签全部保留、逐字不变，不得删关系腾空间。
- KEEP: Preserve every non-target element exactly as on the base image: all remaining objects, their colours, positions and sizes, all other text labels verbatim, arrow directions, background and aspect ratio.
- NODES (keep verbatim): id=N1; label=配体 L; id=N2; label=受体 R; id=N3; label=复合物 LR; id=N4; label=下游信号 S; id=N5; label=细胞响应
- RELATIONS / TRUTH TABLE: direction=N1->N2; id=E1; meaning=结合; source=N1; target=N2; direction=N2->N3; id=E2; meaning=形成复合物; note=原图此箭头画反; source=N2; target=N3; direction=N3->N4; id=E3; meaning=激活; source=N3; target=N4; direction=N4->N5; id=E4; meaning=诱导; note=原图漏画此箭头; source=N4; target=N5; direction=N2-|N5; id=E5; meaning=抑制（需经 N4 旁路）; source=N2; target=N5; direction=N5->N1; id=E6; meaning=反馈（抑制配体可用性）; source=N5; target=N1
- AVOID: Do not add, remove or rewrite any scientific content, label, number, unit or relation that the case did not ask to change; do not invent data or new objects; do not crop out annotations.
- OUTPUT: edited image for this round + updated change log; keep the base canvas size unless the case asks for relayout.
