#!/usr/bin/env python3
"""Deterministic edit planner for the figure-editing skill family (G01-G04).

Reads the runtime case file (/input/case.json, or --case) whose exact field
names may vary between cases, and writes three small text artifacts into
--out:

    edit_plan.json    normalised rounds / targets / protected items / labels
    prompt_pack.md    per-round image-edit prompt blocks (CHANGE / KEEP / ...)
    result.json       skeleton that mirrors the case output_contract keys

The planner never reads images, never calls a network, never uses clocks or
randomness, and never invents scientific content: every string it writes
comes verbatim from the case file, except fixed template labels.

Exit codes: 0 = wrote all three files (even when the case was unusable and
the result is marked partial); 3 = could not write the output directory.
"""
import argparse
import json
import os
import sys

TASK_KINDS = {
    "series_style": {
        "task": "series figure style unification",
        "focus": "Use the case materials and reference style; restyle the series "
                 "consistently without changing scientific content.",
    },
    "relation_diagram": {
        "task": "relation diagram arrow correction and layout reflow",
        "focus": "Fix arrows and reflow the layout to the requested orientation "
                 "while keeping every node, label and relation from the input.",
    },
    "local_version_edit": {
        "task": "localized figure edit with version protection",
        "focus": "Edit only the named object or region on the specified base "
                 "version and preserve all earlier confirmed changes.",
    },
    "label_typography": {
        "task": "label correction and bilingual typesetting",
        "focus": "Correct labels, symbols and units, and typeset the requested "
                 "language version without disturbing the graphics.",
    },
}

ROUND_KEYS = ("round", "rounds", "step", "steps", "edits", "edit_rounds",
              "changes", "operations", "modifications", "revisions", "round_list")
TARGET_KEYS = ("target", "targets", "target_object", "target_region", "region",
               "regions", "object", "objects", "bbox", "mask", "where",
               "edit_region", "locus")
PROTECT_KEYS = ("protect", "protected", "protected_regions", "keep", "keep_list",
                "preserve", "preserved", "must_keep", "invariants", "locked")
BASE_KEYS = ("base", "base_version", "base_figure", "base_image", "base_id",
             "source_version", "from_version", "parent", "parent_version")
TEXT_KEYS = ("label", "labels", "label_table", "texts", "text_table", "glossary",
             "terms", "terminology", "mapping", "translations", "replacements",
             "strings", "correct_text", "corrections")
STYLE_KEYS = ("style", "styles", "style_config", "palette", "colors", "colours",
              "font", "fonts", "typography", "theme", "materials", "assets")
CONTRACT_KEYS = ("output_contract", "outputContract", "outputs_contract",
                 "contract", "required_outputs", "required_fields")
INSTRUCTION_KEYS = ("instruction", "instructions", "edit_instruction", "prompt",
                    "request", "user_request", "description", "goal", "task")

PROMPT_KEEP = ("Preserve every non-target element exactly as on the base image: "
               "all remaining objects, their colours, positions and sizes, all "
               "other text labels verbatim, arrow directions, background and "
               "aspect ratio.")
PROMPT_NEG = ("Do not add, remove or rewrite any scientific content, label, "
              "number, unit or relation that the case did not ask to change; "
              "do not invent data or new objects; do not crop out annotations.")


def _kw(name, needles):
    low = str(name or "").lower()
    return any(n in low for n in needles)


def _find_value(obj, needles, max_depth=2, lists=False):
    """Breadth-first search for the first dict key matching needles."""
    queue = [(obj, 0)]
    while queue:
        cur, d = queue.pop(0)
        if isinstance(cur, dict):
            for k, v in cur.items():
                if _kw(k, needles):
                    if lists and not isinstance(v, (list, dict)):
                        continue
                    if isinstance(v, (dict, list, str, int, float)) and v not in ("", None):
                        return k, v
            if d < max_depth:
                for v in cur.values():
                    if isinstance(v, dict):
                        queue.append((v, d + 1))
    return None, None


def _strings(obj, limit=60):
    out, seen = [], set()

    def rec(v):
        if len(out) >= limit:
            return
        if isinstance(v, str):
            s = v.strip()
            if s and s not in seen:
                seen.add(s)
                out.append(s)
        elif isinstance(v, dict):
            for x in v.values():
                rec(x)
        elif isinstance(v, list):
            for x in v:
                rec(x)

    rec(obj)
    return out


def _scalars(rec):
    return {k: v for k, v in rec.items()
            if isinstance(v, (str, int, float, bool)) and v not in ("", None)}


def _is_round_key(name):
    low = str(name or "").lower()
    if any(bad in low for bad in ("allow", "confirm", "protect", "rounded", "log", "count", "plan", "version")):
        return False
    return low in ROUND_KEYS or "round" in low or low.endswith("edits") or "steps" in low


def _find_rounds_value(case):
    queue = [(case, 0)]
    while queue:
        cur, d = queue.pop(0)
        if isinstance(cur, dict):
            for k, v in cur.items():
                if _is_round_key(k) and isinstance(v, (list, dict, str)) and v not in ("", None):
                    return k, v
            if d < 2:
                for v in cur.values():
                    if isinstance(v, dict):
                        queue.append((v, d + 1))
    return None, None


def _rounds(case):
    key, val = _find_rounds_value(case)
    items = []
    if isinstance(val, list):
        items = val
    elif isinstance(val, dict):
        items = [{str(k): v} for k, v in val.items()]
    elif isinstance(val, str):
        items = [val]
    rounds = []
    for i, it in enumerate(items, 1):
        r = {"round": i, "source": key, "instruction": "", "targets": [],
             "protected": [], "base_version": None, "source_fields": []}
        if isinstance(it, str):
            r["instruction"] = it
        elif isinstance(it, dict):
            r["source_fields"] = sorted(str(k) for k in it.keys())
            sc = _scalars(it)
            for k, v in sc.items():
                if not r["instruction"] and _kw(k, INSTRUCTION_KEYS + ("change", "modify", "edit", "what")):
                    r["instruction"] = str(v)
                if r["base_version"] is None and _kw(k, BASE_KEYS):
                    r["base_version"] = str(v)
            if not r["instruction"]:
                ss = _strings(it, 4)
                r["instruction"] = ss[0] if ss else ""
            _, tg = _find_value(it, TARGET_KEYS, max_depth=1)
            if tg is not None:
                r["targets"] = _strings(tg, 8)
            _, pr = _find_value(it, PROTECT_KEYS, max_depth=1)
            if pr is not None:
                r["protected"] = _strings(pr, 8)
            if r["targets"] == []:
                for k, v in it.items():
                    if _kw(k, TARGET_KEYS) and isinstance(v, (str, list, dict)):
                        r["targets"] = _strings(v, 8)
            if not r["protected"]:
                for k, v in it.items():
                    if _kw(k, PROTECT_KEYS) and isinstance(v, (str, list, dict)):
                        r["protected"] = _strings(v, 8)
        rounds.append(r)
    if not rounds:
        chosen = None
        for name in ("instruction", "instructions", "edit_instruction", "user_request",
                     "request", "prompt", "description", "goal", "task"):
            v = case.get(name)
            if isinstance(v, str) and v.strip():
                chosen = (name, v)
                break
        if chosen is None:
            _, ins = _find_value(case, INSTRUCTION_KEYS, max_depth=2)
            if ins is not None:
                chosen = ("instruction", "; ".join(_strings(ins, 4)))
        if chosen is not None:
            rounds.append({"round": 1, "source": chosen[0], "instruction": chosen[1],
                           "targets": [], "protected": [],
                           "base_version": None, "source_fields": []})
    return rounds


def _labels(case):
    _, val = _find_value(case, TEXT_KEYS, max_depth=2)
    if val is None:
        return []
    rows = []
    if isinstance(val, dict):
        for k, v in val.items():
            if isinstance(v, dict):
                row = {"id": str(k)}
                row.update(_scalars(v))
                rows.append(row)
            elif isinstance(v, list):
                rows.append({"id": str(k), "values": _strings(v, 8)})
            else:
                rows.append({"id": str(k), "value": v})
    elif isinstance(val, list):
        for i, it in enumerate(val, 1):
            if isinstance(it, dict):
                row = {"row": i}
                row.update(_scalars(it))
                for k, v in it.items():
                    if isinstance(v, (list, dict)):
                        row[k] = _strings(v, 6)
                rows.append(row)
            else:
                rows.append({"row": i, "value": it})
    return rows


def _style(case):
    _, val = _find_value(case, STYLE_KEYS, max_depth=2)
    if isinstance(val, dict):
        text = json.dumps(val, ensure_ascii=False, sort_keys=True)
        if len(text) <= 1500:
            return val
        return _scalars(val) or {"keys": sorted(str(k) for k in val.keys())}
    if isinstance(val, list):
        return {"items": _strings(val, 30)}
    if isinstance(val, str):
        return {"note": val}
    return {}


def _contract(case):
    _, val = _find_value(case, CONTRACT_KEYS, max_depth=1)
    if isinstance(val, dict):
        return {"type": "dict", "fields": sorted(str(k) for k in val.keys()),
                "detail": {str(k): (v if isinstance(v, str) else json.dumps(v, ensure_ascii=False))
                           for k, v in val.items()}}
    if isinstance(val, list):
        return {"type": "list", "fields": [str(x) for x in val], "detail": {}}
    if isinstance(val, str):
        return {"type": "str", "fields": [], "detail": {"text": val}}
    return {"type": "none", "fields": [], "detail": {}}


def _case_id(case):
    for k in ("case_id", "caseId", "caseID", "id", "name"):
        v = case.get(k)
        if isinstance(v, (str, int)):
            return str(v)
    _, v = _find_value(case, ("case", "id"), max_depth=1)
    return str(v) if isinstance(v, (str, int)) else None


def build_plan(case, kind):
    meta = TASK_KINDS.get(kind, {"task": kind, "focus": ""})
    rounds = _rounds(case)
    contract = _contract(case)
    labels = _labels(case)
    style = _style(case)
    _, glob_protect = _find_value(case, PROTECT_KEYS, max_depth=1)
    global_protected = _strings(glob_protect, 12) if glob_protect is not None else []
    uncertainties = []
    if not rounds:
        uncertainties.append("no_round_or_instruction_field_found: read case.json manually")
    if contract["type"] == "none":
        uncertainties.append("output_contract_missing: use the fields named in task.md")
    if not labels and kind == "label_typography":
        uncertainties.append("label_table_not_found: transcribe target labels from the case text")
    def _rows(names, limit=30):
        _, val = _find_value(case, names, max_depth=1)
        out = []
        if isinstance(val, list):
            for it in val:
                if isinstance(it, dict):
                    sc = _scalars(it)
                    out.append("; ".join("%s=%s" % (k, v) for k, v in sorted(sc.items())))
                elif isinstance(it, str):
                    out.append(it)
        elif isinstance(val, dict):
            for k, v in val.items():
                if isinstance(v, (str, int, float)):
                    out.append("%s=%s" % (k, v))
                else:
                    out.append("%s: %s" % (k, " / ".join(_strings(v, 6))))
        return out[:limit]

    plan = {
        "case_id": _case_id(case),
        "task": meta["task"],
        "kind": kind,
        "focus": meta["focus"],
        "rounds": rounds,
        "global_protected": global_protected,
        "labels": labels,
        "style": style,
        "nodes": _rows(("nodes", "node_list", "nodes_list", "entities", "objects_list")),
        "relations": _rows(("relations", "edges", "links", "arrows", "relation_list")),
        "output_contract": contract,
        "uncertainties": uncertainties,
    }
    return plan


def prompt_pack(plan):
    lines = ["# Prompt pack (generated from the case; fill any gaps before calling the image tool)", ""]
    for r in plan["rounds"]:
        lines.append("## Round %d" % r["round"])
        if r.get("base_version"):
            lines.append("- BASE VERSION: %s (edit this base only; inherit all earlier confirmed edits)" % r["base_version"])
        lines.append("- CHANGE: %s" % (r["instruction"] or "(read the case instruction for this round)"))
        if r["targets"]:
            lines.append("- TARGET ONLY: %s" % "; ".join(r["targets"]))
        keep = list(r["protected"]) + list(plan.get("global_protected") or [])
        if keep:
            lines.append("- KEEP (protected, must stay pixel-identical or visually unchanged): %s" % "; ".join(keep))
        lines.append("- KEEP: " + PROMPT_KEEP)
        if plan.get("style"):
            lines.append("- STYLE LOCK: %s" % json.dumps(plan["style"], ensure_ascii=False, sort_keys=True))
        if plan.get("labels"):
            parts = []
            for row in plan["labels"][:12]:
                rid = row.get("id", row.get("row", "?"))
                val = row.get("value") or row.get("correct") or row.get("expected") or row.get("text") or row.get("en") or ""
                if not val:
                    others = [str(v) for k, v in sorted(row.items())
                              if k not in ("id", "row", "location") and isinstance(v, (str, int, float))]
                    val = " / ".join(others)
                parts.append("%s: %s" % (rid, str(val)[:70]))
            preview = "; ".join(parts)
            if preview.strip():
                lines.append("- TEXT TABLE (verbatim strings): %s" % preview)
        if plan.get("nodes"):
            lines.append("- NODES (keep verbatim): %s" % "; ".join(plan["nodes"]))
        if plan.get("relations"):
            lines.append("- RELATIONS / TRUTH TABLE: %s" % "; ".join(plan["relations"]))
        lines.append("- AVOID: " + PROMPT_NEG)
        lines.append("- OUTPUT: edited image for this round + updated change log; keep the base canvas size unless the case asks for relayout.")
        lines.append("")
    if not plan["rounds"]:
        lines.append("(no rounds found in the case: write the CHANGE / KEEP blocks manually from the case text)")
        lines.append("")
    return "\n".join(lines)


def skeleton_result(plan, status="planned", issue=None):
    res = {
        "case_id": plan.get("case_id"),
        "task": plan.get("task"),
        "kind": plan.get("kind"),
        "status": status,
        "outputs": {},
        "rounds_planned": len(plan.get("rounds") or []),
        "pending_fields": [],
        "uncertainties": list(plan.get("uncertainties") or []),
    }
    for field in (plan.get("output_contract") or {}).get("fields", []):
        if field not in res:
            res[field] = None
            res["pending_fields"].append(field)
    if issue:
        res["issue"] = issue
    return res


def write_json(path, obj):
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=2, sort_keys=True)
        fh.write("\n")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Plan figure edits from a case JSON.")
    ap.add_argument("--case", default="/input/case.json")
    ap.add_argument("--out", default="/app/output")
    ap.add_argument("--kind", default="series_style", choices=sorted(TASK_KINDS))
    ap.add_argument("--base", default=None, help="optional base directory for relative material paths")
    args = ap.parse_args(argv)
    out = args.out
    try:
        os.makedirs(out, exist_ok=True)
    except OSError as exc:
        sys.stderr.write("cannot create out dir: %s\n" % exc)
        return 3

    case, issue = None, None
    try:
        with open(args.case, "r", encoding="utf-8") as fh:
            case = json.load(fh)
        if not isinstance(case, dict):
            case, issue = None, "invalid_case: top-level JSON is not an object"
    except FileNotFoundError:
        issue = "missing_case: %s not found" % args.case
    except (ValueError, UnicodeDecodeError) as exc:
        issue = "invalid_json: %s" % exc
    except OSError as exc:
        issue = "unreadable_case: %s" % exc

    if case is None:
        empty = {"case_id": None, "task": TASK_KINDS[args.kind]["task"], "kind": args.kind,
                 "focus": "", "rounds": [], "global_protected": [], "labels": [],
                 "style": {}, "output_contract": {"type": "none", "fields": [], "detail": {}},
                 "uncertainties": [issue or "case_unavailable"]}
        plan, status = empty, "partial"
    else:
        plan = build_plan(case, args.kind)
        status = "planned" if plan["rounds"] else "partial"

    if args.base:
        for r in plan["rounds"]:
            r["base_dir"] = args.base
    try:
        write_json(os.path.join(out, "edit_plan.json"), plan)
        with open(os.path.join(out, "prompt_pack.md"), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(prompt_pack(plan))
        write_json(os.path.join(out, "result.json"), skeleton_result(plan, status, issue))
    except OSError as exc:
        sys.stderr.write("cannot write outputs: %s\n" % exc)
        return 3

    print("case_id=%s rounds=%d labels=%d contract_fields=%d status=%s" % (
        plan.get("case_id"), len(plan["rounds"]), len(plan.get("labels") or []),
        len((plan.get("output_contract") or {}).get("fields", [])), status))
    return 0


if __name__ == "__main__":
    sys.exit(main())
