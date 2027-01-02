"""Reproducible synthetic timings. Live cases measure proposals, never auto-run them."""

import argparse
import json
from time import perf_counter

from insightpilot.ai.intent import (
    Action,
    Condition,
    Group,
    Intent,
    QuestionError,
    Sort,
    recognize,
)
from insightpilot.ai.interpretation import (
    MODEL,
    SAMPLE_QUESTIONS,
    interpret_sample,
    local_preview,
)
from insightpilot.ai.providers import Engine, Inference, Provider, ProviderError, Source
from insightpilot.analytics.explore import fields_for
from insightpilot.dashboard.data import sample_orders
from insightpilot.database.local import execute
from insightpilot.semantic.catalog import Catalog

# Expected proposals belong only to evaluation, never to the interpreter.
LIVE_EXPECTED = (
    Intent(Action.REVENUE, Group.REGION, sort=Sort.DESC, limit=1),
    Intent(Action.REVENUE, Group.CATEGORY, sort=Sort.ASC, limit=2),
    Intent(Action.REVENUE, filters=(Condition(Group.REGION, "north"),)),
    Intent(Action.REVENUE, Group.MONTH, filters=(Condition(Group.REGION, "south"),)),
    Intent(Action.AVG_UNITS),
    Intent(Action.ORDERS),
)
RULES = (
    ("What is total revenue?", Intent(Action.REVENUE)),
    ("Break it down by region.", Intent(Action.REVENUE, Group.REGION)),
    ("Show the highest one.", LIVE_EXPECTED[0]),
    (
        "Now show the top 3.",
        Intent(Action.REVENUE, Group.REGION, sort=Sort.DESC, limit=3),
    ),
    ("What about North?", LIVE_EXPECTED[2]),
    (
        "Break that down by month.",
        Intent(Action.REVENUE, Group.MONTH, filters=LIVE_EXPECTED[2].filters),
    ),
    ("Which region generated the highest revenue?", LIVE_EXPECTED[0]),
    (
        "Which region had the lowest sales?",
        Intent(Action.REVENUE, Group.REGION, sort=Sort.ASC, limit=1),
    ),
    (
        "Show me the top 3 categories by revenue.",
        Intent(Action.REVENUE, Group.CATEGORY, sort=Sort.DESC, limit=3),
    ),
    (
        "Top 2 categories by total revenue.",
        Intent(Action.REVENUE, Group.CATEGORY, sort=Sort.DESC, limit=2),
    ),
    ("North region ka total revenue kitna hai?", LIVE_EXPECTED[2]),
    (
        "South region ka revenue kitna hai?",
        Intent(Action.REVENUE, filters=LIVE_EXPECTED[3].filters),
    ),
    ("By month", LIVE_EXPECTED[3]),
    ("How many distinct orders?", Intent(Action.ORDERS)),
    ("Revenue without duplicates.", Intent(Action.COMPARE)),
    ("Average sales", Intent(Action.MEAN)),
    ("How many orders?", None),
    ("Revenue for North", None),
)


def benchmark(live=False):
    frame = sample_orders()
    catalog = Catalog(frame, frame, fields_for(frame, {}), {})
    provider = Provider(Engine.LOCAL, MODEL)
    cases = tuple(zip(SAMPLE_QUESTIONS, LIVE_EXPECTED, strict=True)) if live else RULES
    previous = None
    results = []
    for i, (question, expected) in enumerate(cases, 1):
        inference = Inference()
        start = perf_counter()
        plan = None
        try:
            try:
                intent = recognize(question, previous)
            except QuestionError:
                parsed = perf_counter()
                if not live:
                    raise
                approved = local_preview(provider, Source.SAMPLE, question)
                plan = interpret_sample(
                    catalog,
                    provider,
                    Source.SAMPLE,
                    question,
                    confirmed=approved,
                    inference=inference,
                )
            else:
                parsed = perf_counter()
                if live:
                    raise RuntimeError("Live test must be a genuine rules miss.")
                plan = catalog.plan(intent)
                execute(catalog, plan)
            outcome = "correct" if plan.intent == expected else "incorrect"
        except QuestionError:
            outcome = "clarification"
        except ProviderError:
            outcome = "failed"
        elapsed = perf_counter() - start
        previous = plan.intent if plan and not live else None
        results.append(
            dict(
                case=i,
                outcome=outcome,
                expected_clarification=expected is None,
                rules_ms=round(1000 * (parsed - start), 3),
                model_ms=round(1000 * inference.seconds, 3),
                elapsed_ms=round(elapsed * 1000, 3),
                calls=inference.calls,
                proposal=plan.intent.question if plan else None,
            )
        )
    return dict(
        mode="ollama-proposals" if live else "rules-and-sql",
        cases=results,
        counts={
            k: sum(r["outcome"] == k for r in results)
            for k in ("correct", "incorrect", "clarification", "failed")
        },
        invocations=sum(r["calls"] for r in results),
        mean_ms={
            k: round(sum(r[k] for r in results) / len(results), 3)
            for k in ("rules_ms", "model_ms", "elapsed_ms")
        },
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--approve-local-sample-prompts",
        action="store_true",
        help="Send only the six reviewed synthetic questions to local " + MODEL,
    )
    result = benchmark(parser.parse_args().approve_local_sample_prompts)
    print(json.dumps(result, indent=2))
    return int(
        any(
            row["outcome"]
            != ("clarification" if row["expected_clarification"] else "correct")
            for row in result["cases"]
        )
    )


if __name__ == "__main__":
    raise SystemExit(main())
