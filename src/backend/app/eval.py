"""LLM quality evals: python -m app.eval {run,list}."""

import argparse
import asyncio
import dataclasses
import sys
from pathlib import Path

from sqlalchemy import select

from app.infrastructure.deepseek import open_deepseek_provider
from app.modules.evals.dataset import DatasetError, load_dataset
from app.modules.evals.features.run_eval import EvalOptions, run_eval
from app.modules.evals.models import EvalResult, EvalRun
from app.modules.evals.schemas import RunSummary
from app.shared.config import Settings, get_settings
from app.shared.db import create_engine, create_session_factory
from app.shared.logging import configure_logging


async def run(args: argparse.Namespace) -> None:
    settings = get_settings()
    if args.model:
        settings = settings.model_copy(update={"llm_model": args.model})
    # Per-sample progress is printed below; info logs would only repeat it.
    configure_logging(settings.model_copy(update={"log_level": "WARNING"}))
    dataset = load_dataset(args.dataset)
    if args.sample:
        wanted = set(args.sample)
        dataset = dataclasses.replace(
            dataset, samples=[s for s in dataset.samples if s.id in wanted]
        )
    if args.limit:
        dataset = dataclasses.replace(dataset, samples=dataset.samples[: args.limit])
    if not dataset.samples:
        raise DatasetError("no samples selected")

    done = 0

    def progress(result: EvalResult) -> None:
        nonlocal done
        done += 1
        variant = result.attributes.get("variant", "")
        verdict = "exact" if result.exact_match else f"{len(result.field_errors)} wrong"
        print(
            f"[{done}/{len(dataset.samples)}] {result.sample_id} {variant:<5} "
            f"{verdict:<9} {result.decision or 'failed':<6} {result.error or ''}".rstrip()
        )

    engine = create_engine(settings.database_url)
    try:
        async with (
            open_deepseek_provider(settings) as llm,
            create_session_factory(engine)() as session,
        ):
            options = EvalOptions(
                label=args.label,
                concurrency=args.concurrency,
                supplier_memory=args.supplier_memory,
            )
            eval_run = await run_eval(
                session, llm, settings, dataset, options=options, on_result=progress
            )
    finally:
        await engine.dispose()
    assert eval_run.summary is not None
    print_summary(eval_run, RunSummary.model_validate(eval_run.summary))


def print_summary(run: EvalRun, summary: RunSummary) -> None:
    def pct(value: float | None) -> str:
        return "-" if value is None else f"{value:.1%}"

    rows = [
        ("Run", f"{run.id} ({run.dataset}, {run.model}, {run.prompt_version})"),
        ("Samples", f"{summary.samples} ({summary.failed} failed)"),
        ("Doc type accuracy", pct(summary.doc_type_accuracy)),
        ("Field accuracy", pct(summary.field_accuracy)),
        ("Exact match", pct(summary.exact_match_rate)),
        ("STP rate", f"{pct(summary.stp_rate)} (ceiling {pct(summary.expected_stp_rate)})"),
        ("Unsafe auto-approvals", str(summary.unsafe_auto)),
        (
            "Expected issues found",
            f"{summary.detected_issues}/{summary.expected_issues} ({pct(summary.issue_recall)})",
        ),
        (
            "Cost per document",
            f"${summary.cost_per_document}" if summary.cost_per_document else "-",
        ),
        ("Latency mean / p95", f"{summary.latency_ms_mean} / {summary.latency_ms_p95} ms"),
    ]
    rows += [
        (
            f"  {variant}",
            f"{group.samples} samples, fields {pct(group.field_accuracy)}, "
            f"exact {pct(group.exact_match_rate)}, STP {pct(group.stp_rate)}",
        )
        for variant, group in summary.by_variant.items()
    ]
    if summary.field_errors:
        top = list(summary.field_errors.items())[:8]
        rows.append(("Most wrong fields", ", ".join(f"{path} {n}" for path, n in top)))
    if summary.missed_issues:
        missed = summary.missed_issues.items()
        rows.append(("Missed issues", ", ".join(f"{rule} {n}" for rule, n in missed)))
    if summary.unexpected_issues:
        unexpected = summary.unexpected_issues.items()
        rows.append(("Unexpected issues", ", ".join(f"{rule} {n}" for rule, n in unexpected)))
    width = max(len(name) for name, _ in rows)
    print()
    for name, value in rows:
        print(f"{name:<{width}}  {value}")


async def list_runs(args: argparse.Namespace, settings: Settings) -> None:
    engine = create_engine(settings.database_url)
    try:
        async with create_session_factory(engine)() as session:
            runs = await session.scalars(
                select(EvalRun).order_by(EvalRun.started_at.desc()).limit(args.limit)
            )
            for run in runs:
                summary = RunSummary.model_validate(run.summary) if run.summary else None
                metrics = (
                    f"fields {summary.field_accuracy or 0:.1%} exact {summary.exact_match_rate:.1%}"
                    f" STP {summary.stp_rate:.1%}"
                    if summary
                    else ""
                )
                print(
                    f"{run.started_at:%Y-%m-%d %H:%M} {run.id} {run.status:<9} {run.dataset} "
                    f"{run.model} {run.prompt_version} n={run.sample_count} {metrics} "
                    f"{run.label or ''}".rstrip()
                )
    finally:
        await engine.dispose()


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m app.eval")
    commands = parser.add_subparsers(dest="command", required=True)
    run_parser = commands.add_parser("run", help="extract and score a dataset, store the results")
    run_parser.add_argument("dataset", type=Path, help="directory with manifest.jsonl")
    run_parser.add_argument("--limit", type=int, help="only the first N samples")
    run_parser.add_argument("--sample", action="append", help="sample id (repeatable)")
    run_parser.add_argument("--concurrency", type=int, default=4)
    run_parser.add_argument(
        "--supplier-memory",
        action="store_true",
        help="show other samples of the same supplier to the model (needs repeated suppliers)",
    )
    run_parser.add_argument("--model", help="override LLM_MODEL")
    run_parser.add_argument("--label", help="free-text note stored with the run")
    list_parser = commands.add_parser("list", help="show recent runs")
    list_parser.add_argument("--limit", type=int, default=20)
    args = parser.parse_args(argv)
    try:
        if args.command == "run":
            asyncio.run(run(args))
        else:
            asyncio.run(list_runs(args, get_settings()))
    except DatasetError as error:
        sys.exit(f"Error: {error}")


if __name__ == "__main__":
    main()
