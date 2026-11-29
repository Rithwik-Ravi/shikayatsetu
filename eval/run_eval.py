"""Evaluation harness for ShikayatSetu.

Reads `eval/cases.jsonl` (30 realistic multi-turn and single-turn cases across `dev` and `test` splits),
runs each utterance sequence through the stateless deterministic pipeline, prints per-split
and overall accuracy, and writes `eval/results.md` automatically.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any, Dict, List

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.engine import determine_turn_outcome
from app.extract import extract_turn
from app.models import ComplaintState

CASES_PATH = Path(__file__).resolve().parent / "cases.jsonl"
RESULTS_PATH = Path(__file__).resolve().parent / "results.md"


def load_cases(path: Path = CASES_PATH) -> List[Dict[str, Any]]:
    cases: List[Dict[str, Any]] = []
    with open(path, "r", encoding="utf-8") as fh:
        for line in fh:
            stripped = line.strip()
            if stripped:
                cases.append(json.loads(stripped))
    return cases


def evaluate_case(case: Dict[str, Any]) -> Dict[str, Any]:
    state: ComplaintState | None = None
    today = case.get("today", "2026-11-29")
    lang = case.get("lang", "hi-IN")
    verdict = None

    for utterance in case["utterances"]:
        state = extract_turn(state, utterance, today_str=today)
        state, verdict, _, _, _ = determine_turn_outcome(state, lang=lang, today_str=today)

    assert verdict is not None
    actual_status = verdict.status
    actual_forum = verdict.forum
    exp_status = case["expected_status"]
    exp_forum = case["expected_forum"]

    status_ok = actual_status == exp_status
    forum_ok = actual_forum == exp_forum
    passed = status_ok and forum_ok

    return {
        "id": case["id"],
        "split": case["split"],
        "description": case.get("description", ""),
        "expected_status": exp_status,
        "actual_status": actual_status,
        "expected_forum": exp_forum,
        "actual_forum": actual_forum,
        "status_ok": status_ok,
        "forum_ok": forum_ok,
        "passed": passed,
    }


def run_evaluation(split_filter: str | None = None, write_markdown: bool = True) -> int:
    all_cases = load_cases()
    if split_filter:
        cases = [c for c in all_cases if c["split"] == split_filter]
    else:
        cases = all_cases

    results = [evaluate_case(c) for c in cases]

    splits: Dict[str, List[Dict[str, Any]]] = {}
    for r in results:
        splits.setdefault(r["split"], []).append(r)

    print("=" * 72)
    print("ShikayatSetu Deterministic Pre-Flight Evaluation Results")
    print("=" * 72)

    for sp_name in ("dev", "test"):
        if sp_name not in splits:
            continue
        sp_res = splits[sp_name]
        total = len(sp_res)
        passed = sum(1 for r in sp_res if r["passed"])
        status_acc = sum(1 for r in sp_res if r["status_ok"]) / total * 100.0
        forum_acc = sum(1 for r in sp_res if r["forum_ok"]) / total * 100.0
        joint_acc = passed / total * 100.0
        print(
            f"Split [{sp_name.upper():4s}]: {passed:2d}/{total:2d} passed "
            f"(Joint: {joint_acc:5.1f}% | Status: {status_acc:5.1f}% | Forum: {forum_acc:5.1f}%)"
        )

    total_all = len(results)
    passed_all = sum(1 for r in results if r["passed"])
    overall_acc = (passed_all / total_all * 100.0) if total_all else 0.0
    print("-" * 72)
    print(f"OVERALL     : {passed_all:2d}/{total_all:2d} passed ({overall_acc:5.1f}%)")
    print("=" * 72)

    failures = [r for r in results if not r["passed"]]
    for f in failures:
        print(
            f"[FAIL] {f['id']} ({f['split']}): expected ({f['expected_status']}, {f['expected_forum']}), "
            f"got ({f['actual_status']}, {f['actual_forum']})"
        )

    if write_markdown and split_filter is None:
        _write_results_md(results, splits)

    return 0 if overall_acc >= 80.0 else 1


def _write_results_md(results: List[Dict[str, Any]], splits: Dict[str, List[Dict[str, Any]]]) -> None:
    lines: List[str] = [
        "# ShikayatSetu Evaluation Results (`eval/results.md`)",
        "",
        "> **Note:** Generated automatically by `python eval/run_eval.py`. Never hand-edited.",
        "",
        "## Summary Metrics",
        "",
        "| Split | Cases | Status Accuracy | Forum Accuracy | Joint Exact Match |",
        "| :--- | :---: | :---: | :---: | :---: |",
    ]

    for sp_name in ("dev", "test"):
        sp_res = splits.get(sp_name, [])
        if not sp_res:
            continue
        tot = len(sp_res)
        s_ok = sum(1 for r in sp_res if r["status_ok"])
        f_ok = sum(1 for r in sp_res if r["forum_ok"])
        j_ok = sum(1 for r in sp_res if r["passed"])
        lines.append(
            f"| **{sp_name}** | {tot} | {s_ok}/{tot} ({s_ok/tot*100:.1f}%) | "
            f"{f_ok}/{tot} ({f_ok/tot*100:.1f}%) | **{j_ok}/{tot} ({j_ok/tot*100:.1f}%)** |"
        )

    tot_all = len(results)
    s_all = sum(1 for r in results if r["status_ok"])
    f_all = sum(1 for r in results if r["forum_ok"])
    j_all = sum(1 for r in results if r["passed"])
    lines.append(
        f"| **Overall** | **{tot_all}** | **{s_all}/{tot_all} ({s_all/tot_all*100:.1f}%)** | "
        f"**{f_all}/{tot_all} ({f_all/tot_all*100:.1f}%)** | **{j_all}/{tot_all} ({j_all/tot_all*100:.1f}%)** |"
    )

    lines.extend(
        [
            "",
            "## Per-Case Breakdown",
            "",
            "| ID | Split | Description | Expected Status | Actual Status | Expected Forum | Actual Forum | Result |",
            "| :--- | :---: | :--- | :---: | :---: | :--- | :--- | :---: |",
        ]
    )

    for r in results:
        badge = "PASS" if r["passed"] else "FAIL"
        lines.append(
            f"| `{r['id']}` | `{r['split']}` | {r['description']} | `{r['expected_status']}` | "
            f"`{r['actual_status']}` | {r['expected_forum']} | {r['actual_forum']} | **{badge}** |"
        )

    lines.append("")
    RESULTS_PATH.write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run ShikayatSetu evaluation suite.")
    parser.add_argument("--split", choices=["dev", "test"], default=None, help="Run only dev or test split.")
    args = parser.parse_args()
    sys.exit(run_evaluation(split_filter=args.split, write_markdown=(args.split is None)))
