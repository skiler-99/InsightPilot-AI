"""Export the built-in synthetic business review without a dashboard session."""

import argparse
from datetime import date
from decimal import Decimal
from pathlib import Path

from insightpilot.ai.providers import Source
from insightpilot.analytics.explore import fields_for
from insightpilot.analytics.investigation import Interval
from insightpilot.dashboard.data import sample_orders
from insightpilot.monitoring.revenue import Direction, Rule
from insightpilot.reporting import Options, Snapshot, capture, render_pdf
from insightpilot.semantic.catalog import Catalog


def sample_review() -> Snapshot:
    orders = sample_orders()
    catalog = Catalog(orders, orders, fields_for(orders, {}), {})
    options = Options(
        intervals=(
            Interval(date(2026, 1, 1), date(2026, 1, 11)),
            Interval(date(2026, 2, 1), date(2026, 2, 11)),
        ),
        forecast=True,
        changes=("10", "-5"),
        rule=Rule(Direction.RISE, Decimal("17.77")),
    )
    return capture(catalog, options, origin=Source.SAMPLE)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path("outputs"))
    directory = parser.parse_args().output_dir
    base = directory / "InsightPilot_Sample_Report_17"
    files = base.with_suffix(".json"), base.with_suffix(".pdf")
    if any(path.exists() for path in files):
        parser.error("Report already exists. Choose a fresh --output-dir.")
    snapshot = sample_review()
    pdf = render_pdf(snapshot)
    directory.mkdir(parents=True, exist_ok=True)
    for path, payload in zip(files, (snapshot.json, pdf), strict=True):
        with path.open("xb") as stream:
            stream.write(payload)
        print(path.name)


if __name__ == "__main__":
    main()
