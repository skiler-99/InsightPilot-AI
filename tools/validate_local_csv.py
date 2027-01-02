"""Opt-in read-only reconciliation. Print aggregates only. Never run in CI."""

import argparse
import csv
import json
import sys
from collections import Counter, defaultdict
from decimal import Decimal, localcontext
from time import perf_counter

import pandas as pd

from insightpilot.analytics.local_csv import Operation, calculate, distinct_nonempty
from insightpilot.ingestion import IngestionError
from insightpilot.ingestion.local_csv import Folder, LocalFile, Profile, inspect_csv

TABLES = (
    "category_translation_cleaned",
    "customers_cleaned",
    "geolocation_cleaned",
    "geolocation_zip_lookup",
    "orders_cleaned",
    "order_items_cleaned",
    "payments_cleaned",
    "products_cleaned",
    "reviews_cleaned",
    "sellers_cleaned",
)
GEO = "geolocation_cleaned"
GROUPS = {
    GEO: "geolocation_state",
    "orders_cleaned": "order_status",
    "payments_cleaned": "payment_type",
}
MEASURES = {
    "order_items_cleaned": ("price", "freight_value"),
    "payments_cleaned": ("payment_value",),
}


def peak_mib():
    if sys.platform == "win32":
        import ctypes as ct
        from ctypes import wintypes

        class Counters(ct.Structure):
            _fields_ = [
                ("size", wintypes.DWORD),
                ("faults", wintypes.DWORD),
                ("peak", ct.c_size_t),
                ("rest", ct.c_size_t * 7),
            ]

        counters = Counters()
        counters.size = ct.sizeof(counters)
        process = ct.windll.kernel32.GetCurrentProcess
        process.restype = wintypes.HANDLE
        info = ct.windll.psapi.GetProcessMemoryInfo
        info.argtypes = [wintypes.HANDLE, ct.POINTER(Counters), wintypes.DWORD]
        if not info(process(), ct.byref(counters), counters.size):
            raise OSError("Peak working set unavailable.")
        return round(counters.peak / 1024**2, 2)
    import resource

    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return round(peak / (1024**2 if sys.platform == "darwin" else 1024), 2)


def benchmark(source: LocalFile):
    started = perf_counter()
    profile = inspect_csv(source)
    split = perf_counter()
    groups = calculate(
        profile, Operation.COUNT, group=profile.columns.index(GROUPS[GEO])
    )
    end = perf_counter()
    if sum(g.value for g in groups) != profile.rows:
        raise ValueError("Grouped coverage")
    return dict(
        rows=profile.rows,
        bytes=source.size,
        groups=len(groups),
        profile_s=round(split - started, 3),
        group_s=round(end - split, 3),
        total_s=round(end - started, 3),
        peak_process_mib=peak_mib(),
    )


def metadata(folder):
    definitions = defaultdict(list)
    with folder.choices()["processed_schema_metadata.csv"].open() as f:
        for row in csv.reader(line.decode("utf-8-sig") for line in f):
            if row[1].isdigit():
                definitions[row[0]].append((row[2], int(row[4])))
    if len(definitions) != 10 or sum(map(len, definitions.values())) != 194:
        raise ValueError("Schema inventory")
    return {
        tuple(k for k, _ in rows): tuple(n for _, n in rows)
        for rows in definitions.values()
    }


def reconcile(profile: Profile, name, expected_empty):
    """Compare every decoded field in order with pandas' chunked C parser."""
    columns = profile.columns
    key = GROUPS.get(name)
    measures = MEASURES.get(name, ())
    counts = Counter()
    amounts = {m: defaultdict(Decimal) for m in measures}
    valid = {m: Counter() for m in measures}
    empty = [0] * len(columns)
    distinct = set()
    rows = 0
    checks = set()

    def reference(chunks):
        nonlocal rows
        for chunk in chunks:
            if tuple(chunk.columns) != columns:
                raise ValueError("Headers differ")
            rows += len(chunk)
            for i, n in enumerate(chunk.eq("").sum()):
                empty[i] += int(n)
            for col in columns:
                if "zip" in col:
                    checks.add("ZIP text")
                    if (
                        "leading zero" not in checks
                        and chunk[col].str.fullmatch(r"0[0-9]+").any()
                    ):
                        checks.add("leading zero")
                if col.endswith("_id"):
                    checks.add("ID text")
                if "timestamp" in col:
                    checks.add("timestamp text")
            if name == "order_items_cleaned":
                distinct.update(x for x in chunk["order_id"] if x)
            if "accented text" not in checks and any(
                any("\u00c0" <= c <= "\u024f" for c in value)
                for values in chunk.itertuples(index=False, name=None)
                for value in values
                if not value.isascii()
            ):
                checks.add("accented text")
            keys = chunk[key] if key else [None] * len(chunk)
            counts.update(k or None for k in keys)
            for m in measures:
                for label, raw in zip(keys, chunk[m], strict=True):
                    if raw:
                        amounts[m][label or None] += Decimal(raw)
                        valid[m][label or None] += 1
            yield from chunk.itertuples(index=False, name=None)

    with (
        profile.source.open() as stream,
        pd.read_csv(
            stream,
            chunksize=4096,
            engine="c",
            encoding="utf-8-sig",
            dtype=str,
            na_filter=False,
            skip_blank_lines=False,
        ) as chunks,
    ):
        reference_rows = reference(chunks)

        def compare(row):
            if tuple(row) != next(reference_rows, None):
                raise ValueError("Decoded fields differ")

        profile.visit(compare)
        if next(reference_rows, None) is not None:
            raise ValueError("Missing rows")
    if rows != profile.rows or tuple(empty) != profile.empty:
        raise ValueError("Profile mismatch")
    result = dict(
        rows=rows,
        columns=len(columns),
        empty=sum(empty),
        fields_equal=True,
        metadata_differences=sum(
            a != b for a, b in zip(expected_empty, empty, strict=True)
        ),
        checked=sorted(checks),
    )
    group = columns.index(key) if key else None
    if key:
        groups = calculate(profile, Operation.COUNT, group=group)
        if {g.label: g.value for g in groups} != dict(counts):
            raise ValueError("Grouped rows differ")
        result.update(
            groups=len(groups),
            group_rows=sum(g.value for g in groups),
            empty_keys=counts[None],
        )
    if name == "order_items_cleaned":
        actual = distinct_nonempty(profile, columns.index("order_id"))
        if actual != len(distinct):
            raise ValueError("Distinct count differs")
        result["distinct_orders"] = actual
    for m in measures:
        groups = calculate(
            profile, Operation.SUM, group=group, measure=columns.index(m)
        )
        if {g.label: g.rows for g in groups} != dict(counts) or any(
            g.invalid
            or g.valid != valid[m][g.label]
            or g.value != (amounts[m][g.label] if valid[m][g.label] else None)
            for g in groups
        ):
            raise ValueError("Measure mismatch")
        result[m] = str(sum((g.value for g in groups if g.valid), Decimal(0)))
        result[m + "_empty"] = sum(g.empty for g in groups)
    profile.verify()
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--project", required=True, help="Local project with data/processed and reports"
    )
    parser.add_argument(
        "--benchmark",
        action="store_true",
        help="Largest CSV only, in a fresh interpreter",
    )
    args = parser.parse_args()
    stage = "setup"
    try:
        project = Folder.approve(args.project)
        files = Folder.approve(project.path / "data" / "processed").choices()
        if args.benchmark:
            print(json.dumps(benchmark(files[GEO + ".csv"])))
            return 0
        schema = metadata(Folder.approve(project.path / "reports"))
        mismatches = 0
        with localcontext() as ctx:
            ctx.prec = 60
            for i, name in enumerate(TABLES, 1):
                stage = f"table {i} profile"
                source = files[name + ".csv"]
                start = perf_counter()
                profile = inspect_csv(source)
                elapsed = perf_counter() - start
                stage = f"table {i} reconciliation"
                result = reconcile(profile, name, schema.pop(profile.columns))
                mismatches += result["metadata_differences"]
                print(
                    json.dumps(
                        dict(
                            table=i,
                            bytes=source.size,
                            profile_s=round(elapsed, 3),
                            **result,
                        )
                    ),
                    flush=True,
                )
        return int(bool(mismatches or schema))
    except (
        OSError,
        KeyError,
        ValueError,
        ArithmeticError,
        MemoryError,
        IndexError,
        csv.Error,
    ) as error:
        reason = (
            error.code if isinstance(error, IngestionError) else type(error).__name__
        )
        print(
            f"Validation stopped at {stage} ({reason}). Check local exports, schema and limits.",
            file=sys.stderr,
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
