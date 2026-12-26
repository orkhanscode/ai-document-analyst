"""Run opt-in live research checks; no model calls without --run."""

import argparse
import asyncio
import json
import time
from datetime import UTC, datetime
from pathlib import Path


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--run",
        action="store_true",
        help="Enable paid model calls and database retrieval",
    )
    parser.add_argument("--case", help="Run one case ID")
    args = parser.parse_args()
    cases = json.loads(Path(__file__).with_name("cases.json").read_text())
    cases = [case for case in cases if not args.case or case["id"] == args.case]
    if not cases:
        parser.error("Unknown case ID")
    if not args.run:
        for case in cases:
            print(case["id"] + ": " + case["question"])
        print("Add --run to execute paid, live-service checks.")
        return
    from app.assistant.agent import answer_question
    from app.config import settings
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

    engine = create_async_engine(settings.sqlalchemy_database_url)
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    results = []
    try:
        for case in cases:
            started = time.monotonic()
            try:
                async with asyncio.timeout(settings.agent_timeout_seconds):
                    answer, evidence = await answer_question(
                        case["question"], [], sessions, lambda status: None
                    )
                tickers = {evidence[c.chunk_id].ticker for c in answer.citations}
                passed = answer.insufficient_evidence == case[
                    "expected_refusal"
                ] and set(case["expected_tickers"]).issubset(tickers)
                result = {
                    **case,
                    "passed": passed,
                    "answer": answer.model_dump(mode="json"),
                    "retrieved_tickers": sorted(tickers),
                }
            except Exception as exc:  # noqa: BLE001 - Preserve the report and continue remaining evaluation cases.
                result = {**case, "passed": False, "error_type": type(exc).__name__}
            result["seconds"] = round(time.monotonic() - started, 2)
            results.append(result)
            print(case["id"], "PASS" if result["passed"] else "FAIL", flush=True)
    finally:
        await engine.dispose()
    output = Path(__file__).resolve().parents[2] / "data/eval-results"
    output.mkdir(parents=True, exist_ok=True)
    report = output / (datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ") + ".json")
    report.write_text(
        json.dumps(
            {
                "scope": "Coverage/refusal and pipeline validation checks; not an independent factual-accuracy benchmark",
                "results": results,
            },
            indent=2,
        )
        + "\n"
    )
    print(report)
    if not all(result["passed"] for result in results):
        raise SystemExit(1)


if __name__ == "__main__":
    asyncio.run(main())
