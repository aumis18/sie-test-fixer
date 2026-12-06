"""Command line: doctor, run, eval."""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from datetime import datetime, timezone
from typing import Any

from sie_fixer import __version__
from sie_fixer.cases import load_cases, load_probes
from sie_fixer.chunking import chunk_tree
from sie_fixer.config import (
    ENCODE_MODEL,
    EXTRACT_MODEL,
    LOCAL_SIE_URL,
    SCORE_MODEL,
    Settings,
    load_settings,
)
from sie_fixer.perception import PerceptionError, build_perception
from sie_fixer.redact import redact
from sie_fixer.report import aggregate, score_methods, slim_case, write_json
from sie_fixer.retrieval import retrieve, retrieve_many
from sie_fixer.sandbox import apply_unique_edit, make_sandbox
from sie_fixer.testing_support import failure_text, run_pytest
from sie_fixer.warmup import DEFAULT_PROVISION_TIMEOUT_S, warmup


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="sie-fixer", description="Fix a failing pytest with Superlinked SIE.")
    parser.add_argument("--version", action="version", version=f"sie-fixer {__version__}")
    sub = parser.add_subparsers(dest="cmd", required=True)

    doctor = sub.add_parser("doctor", help="Call SIE encode, score, and extract once.")
    doctor.add_argument("--allow-fake", action="store_true")

    run = sub.add_parser("run", help="Reproduce a seeded failure, retrieve, maybe patch, rerun pytest.")
    run.add_argument("--case", default="all", help="Case id or 'all'.")
    run.add_argument("--allow-fake", action="store_true", help="Offline fake SIE and fake chat. Not demo evidence.")

    ev = sub.add_parser("eval", help="Measure retrieval hit@k. Does not call the chat model.")
    ev.add_argument("--allow-fake", action="store_true")

    warm = sub.add_parser("warmup", help="One tiny encode, score, and extract call so models are loaded.")
    warm.add_argument("--allow-fake", action="store_true")

    args = parser.parse_args(argv)
    try:
        settings = load_settings(allow_fake=bool(getattr(args, "allow_fake", False)))
    except SystemExit as exc:
        print(exc, file=sys.stderr)
        return 2
    try:
        if args.cmd == "doctor":
            return _doctor(settings)
        if args.cmd == "run":
            return _run(settings, args.case)
        if args.cmd == "eval":
            return _eval(settings)
        if args.cmd == "warmup":
            return _warmup(settings)
    except PerceptionError as exc:
        print(redact(str(exc)), file=sys.stderr)
        return 2
    return 2


def _warmup(settings: Settings) -> int:
    perception = build_perception(settings)
    try:
        rows = warmup(perception, provision_timeout_s=DEFAULT_PROVISION_TIMEOUT_S)
    finally:
        close = getattr(perception, "close", None)
        if close:
            close()
    print(f"backend: {perception.backend}")
    print(f"base_url: {_resolved_base(settings, perception)}")
    print(f"provision_timeout_s: {DEFAULT_PROVISION_TIMEOUT_S:.0f}")
    for row in rows:
        print(f"{row['call']}: {row['model']} {row['seconds']:.3f}s")
    return 0


def _doctor(settings: Settings) -> int:
    perception = build_perception(settings)
    try:
        vectors = perception.encode(["A parcel missed the inland plateau band."], is_query=True)
        scored = perception.score(
            "inland plateau postal band",
            [
                ("zones", "Closed prefix ranges. The inland plateau is 450 through 459."),
                ("weather", "The afternoon is sunny and dry."),
            ],
        )
        extracted = perception.extract(
            "AssertionError while rating postal code 45912 in function assign_zone of file zones.py"
        )
    finally:
        close = getattr(perception, "close", None)
        if close:
            close()
    top = scored[0].item_id if scored else None
    print(f"backend: {perception.backend}")
    print(f"base_url: {_resolved_base(settings, perception)}")
    if perception.backend == "sie-serverless":
        print("auth: Authorization Bearer from SIE_API_KEY (value not printed)")
    print(f"encode_model: {perception.encode_model} dim={len(vectors[0]) if vectors else 0}")
    print(f"score_model: {perception.score_model} top={top}")
    labels = ", ".join(f"{item.get('label')}={item.get('text')}" for item in extracted.get("entities") or []) or "none"
    print(f"extract_model: {extracted.get('model') or perception.extract_model}")
    print(f"extract: {labels}")
    observed = getattr(perception, "observed_models", None)
    if observed:
        print("server_reported_models: " + json.dumps(observed, sort_keys=True))
    served = getattr(perception, "served_by", None)
    if served:
        print("served_by: " + ",".join(served))
    if not settings.demo_evidence:
        print("demo_evidence: false (fake mode)")
    print("configured_models: " + json.dumps(
        {"encode": ENCODE_MODEL, "score": SCORE_MODEL, "extract": EXTRACT_MODEL}
    ))
    return 0


def _run(settings: Settings, case_id: str) -> int:
    from sie_fixer.runner import attach_gold_ranks, build_chat, make_ledger, run_case

    cases = load_cases()
    if case_id != "all":
        cases = [case for case in cases if case.id == case_id]
        if not cases:
            print(f"unknown case {case_id}", file=sys.stderr)
            return 2
    perception = build_perception(settings)
    ledger = make_ledger(settings)
    chat = build_chat(settings, ledger)
    reports = []
    try:
        for case in cases:
            print(f"== {case.id}: {case.title}")
            report = run_case(
                case,
                sample_dir=settings.sample_dir,
                perception=perception,
                chat=chat,
                settings=settings,
                ledger=ledger,
            )
            attach_gold_ranks(report)
            slim_case(report)
            reports.append(report)
            before = report.get("before") or {}
            after = report.get("after") or {}
            print(
                f"   outcome={report.get('outcome')} "
                f"pytest {before.get('failed')} failed -> {after.get('failed')} failed "
                f"llm_calls={report.get('llm_calls_case')} "
                f"blocked={report.get('blocked_untrusted')} "
                f"elapsed_s={report.get('elapsed_s')}"
            )
            print(f"   {_top_scores(report)}")
            if report.get("why"):
                print(f"   {report['why']}")
    finally:
        close = getattr(perception, "close", None)
        if close:
            close()
    payload = _envelope(settings, ledger, chat, perception)
    payload["cases"] = reports
    payload["pytest"] = _pytest_rollups(reports)
    path = settings.results_dir / "run.json"
    write_json(path, payload)
    _write_policy(settings, reports)
    print(f"wrote {path}")
    if not payload["demo_evidence"]:
        print("demo_evidence: false")
    return 0


def _eval(settings: Settings) -> int:
    perception = build_perception(settings)
    try:
        probe_rows = _probe_rows(perception, settings)
        case_rows = _case_failure_rows(perception, settings)
    finally:
        close = getattr(perception, "close", None)
        if close:
            close()
    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        **_evidence(settings),
        "sie": _sie_block(settings, perception),
        "probes": {"summary": aggregate(probe_rows), "rows": probe_rows},
        "case_failures": {"summary": aggregate(case_rows), "rows": case_rows},
        "note": "eval does not call the chat model. Pass/fail after a patch is in results/run.json.",
    }
    path = settings.results_dir / "eval.json"
    write_json(path, payload)
    _print_summary("probes", payload["probes"]["summary"])
    _print_summary("case failures", payload["case_failures"]["summary"])
    print(f"wrote {path}")
    return 0


def _probe_rows(perception: Any, settings: Settings) -> list[dict[str, Any]]:
    chunks = chunk_tree(settings.sample_dir / "src")
    probes = load_probes()
    found = retrieve_many([probe["query"] for probe in probes], chunks, perception)
    rows = []
    for probe, retrieval in zip(probes, found):
        rows.append(
            {
                "id": probe["id"],
                "gold_id": probe["gold_id"],
                "query": probe["query"],
                "methods": score_methods(retrieval, probe["gold_id"]),
                "rerank_ok": retrieval.rerank_ok,
                "rerank_margin": _margin(retrieval),
            }
        )
    return rows


def _case_failure_rows(perception: Any, settings: Settings) -> list[dict[str, Any]]:
    rows = []
    for case in load_cases():
        sandbox = make_sandbox(settings.sample_dir)
        try:
            for edit in case.edits:
                error = apply_unique_edit(sandbox, edit["path"], edit["old"], edit["new"])
                if error:
                    raise PerceptionError(error)
            before = run_pytest(sandbox)
            query = failure_text(before) or case.title
            chunks = chunk_tree(sandbox / "src")
            retrieval = retrieve(query, chunks, perception)
            rows.append(
                {
                    "id": case.id,
                    "gold_id": case.gold_id,
                    "query": query,
                    "pytest_failed_before": (before.get("summary") or {}).get("failed"),
                    "methods": score_methods(retrieval, case.gold_id),
                    "rerank_ok": retrieval.rerank_ok,
                    "rerank_margin": _margin(retrieval),
                }
            )
        finally:
            shutil.rmtree(sandbox, ignore_errors=True)
    return rows


def _margin(retrieval: Any) -> float | None:
    scores = retrieval.rerank.scores
    if len(scores) < 2:
        return None
    return round(float(scores[0] - scores[1]), 4)


def _envelope(settings: Settings, ledger: Any, chat: Any, perception: Any) -> dict[str, Any]:
    model = getattr(chat, "model", None) if chat else None
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        **_evidence(settings),
        "sie": _sie_block(settings, perception),
        "llm": {
            "mode": settings.llm_mode,
            "model": model or settings.llm_model,
            "base_url": settings.llm_base_url if settings.llm_mode == "real" else None,
            "key_present": bool(settings.llm_api_key),
            **ledger.as_dict(),
        },
    }


def _top_scores(report: dict[str, Any]) -> str:
    """One line of the top-5 rerank scores so a live run can calibrate the margin."""
    retrieval = report.get("retrieval") or {}
    rerank = retrieval.get("sie_rerank") or {}
    pairs = list(zip(rerank.get("ids") or [], rerank.get("scores") or []))[:5]
    if not pairs:
        return "rerank top5: (none)"
    shown = ", ".join(
        f"{float(score):.4f}:{str(chunk_id).split('::')[-1]}" for chunk_id, score in pairs
    )
    margin = report.get("rerank_margin")
    margin_text = f"{float(margin):.4f}" if isinstance(margin, (int, float)) else "n/a"
    return f"rerank top5: {shown} (margin {margin_text})"


def _resolved_base(settings: Settings, perception: Any) -> str:
    resolved = getattr(perception, "resolved_base_url", None) if perception else None
    if resolved:
        return str(resolved)
    if settings.sie_base_url:
        return settings.sie_base_url
    if settings.sie_api_key:
        return "https://api.superlinked.com"
    return LOCAL_SIE_URL


def _sie_block(settings: Settings, perception: Any) -> dict[str, Any]:
    observed = getattr(perception, "observed_models", {}) if perception else {}
    base_url = _resolved_base(settings, perception)
    loopback = "127.0.0.1" in base_url or "localhost" in base_url
    return {
        "mode": settings.sie_mode,
        "backend": getattr(perception, "backend", None) or (
            "sie-serverless" if "api.superlinked.com" in base_url else "sie-server"
        ),
        "base_url": base_url,
        "auth": "Authorization: Bearer" if "api.superlinked.com" in base_url else None,
        "device": "cpu" if loopback else None,
        "device_note": "Loopback runs are started with scripts/start_sie_cpu.sh --device cpu." if loopback else None,
        "models": {
            "encode": ENCODE_MODEL,
            "score": SCORE_MODEL,
            "extract": EXTRACT_MODEL,
        },
        "server_reported_models": observed,
        "served_by": sorted(set(getattr(perception, "served_by", None) or [])) or None,
        "calls": ["encode", "score", "extract"],
    }


def _evidence(settings: Settings) -> dict[str, bool]:
    real_sie = settings.sie_mode == "real" and not settings.allow_fake
    return {
        "demo_evidence": real_sie,
        "patch_evidence": real_sie and settings.llm_mode == "real" and bool(settings.llm_api_key),
    }


def _pytest_rollups(reports: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "cases": len(reports),
        "fixed": sum(1 for report in reports if report.get("outcome") == "fixed"),
        "unsure": sum(1 for report in reports if report.get("outcome") == "unsure"),
        "not_fixed": sum(1 for report in reports if report.get("outcome") == "not_fixed"),
        "no_llm": sum(1 for report in reports if report.get("outcome") == "no_llm"),
        "errors": sum(1 for report in reports if report.get("outcome") == "error"),
    }


def _write_policy(settings: Settings, reports: list[dict[str, Any]]) -> None:
    path = settings.results_dir / "policy.jsonl"
    lines = []
    for report in reports:
        for event in report.get("policy_events") or []:
            row = dict(event)
            row["case"] = report.get("id")
            lines.append(json.dumps(row, sort_keys=True))
    path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")


def _print_summary(title: str, summary: dict[str, Any]) -> None:
    print(f"{title} n={summary.get('n')}")
    for method in ("no_retrieval", "keyword", "sie_encode", "sie_rerank"):
        block = summary.get(method) or {}
        print(f"  {method:14} hit@1={block.get('hit_at_1')} hit@5={block.get('hit_at_5')}")


if __name__ == "__main__":
    raise SystemExit(main())
