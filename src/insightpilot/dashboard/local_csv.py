"""The opt-in CSV workspace has no table, analytics history or provider route."""

import json
import os
from decimal import Decimal, localcontext
from fractions import Fraction

import pandas as pd
import streamlit as st

from insightpilot.analytics.local_csv import Operation, calculate
from insightpilot.ingestion import IngestionError
from insightpilot.ingestion.local_csv import Folder, Profile, inspect_csv


def configured_folder() -> Folder | None:
    scope = os.environ.get("INSIGHTPILOT_CSV_SCOPE")
    if not scope or st.get_option("server.address") != "127.0.0.1":
        return None
    try:
        path, device, inode = json.loads(scope)
        folder = Folder.approve(path)
        if folder.identity == (device, inode):
            return folder
    except (ValueError, TypeError, OSError):
        pass
    st.warning("Local CSV folder unavailable. Restart with a trusted local folder.")
    return None


def choose(folder: Folder, replace):
    state = st.session_state
    try:
        refresh = st.button("Refresh CSV list", width="stretch")
        if "csv_choices" not in state or refresh:
            state.csv_choices = folder.choices()
            state.csv_list_id = state.get("csv_list_id", 0) + 1
        choices = state.csv_choices
        if not choices:
            st.info("No direct CSV files available in the approved folder.")
            return
        name = st.selectbox(
            "Local CSV",
            list(choices),
            index=None,
            placeholder="Select a CSV file",
            key=f"pick-{state.csv_list_id}",
        )
        if st.button(
            "Open large CSV", disabled=name is None, type="primary", width="stretch"
        ):
            selected = choices.get(name)
            if selected is None or selected.folder != folder:
                raise IngestionError("path", "Refresh the list and choose a file.")
            with st.spinner("Validating every record and counting empty fields…"):
                loaded = inspect_csv(selected)
            replace()
            state.large_profile = loaded
            st.rerun()
    except IngestionError as error:
        st.error(str(error))


def current(folder, profile):
    if folder is None or folder != profile.source.folder:
        return False
    try:
        profile.verify()
    except IngestionError:
        return False
    return True


def _display(value):
    if value is None:
        return "Unavailable"
    if isinstance(value, Fraction):
        with localcontext() as ctx:
            ctx.prec = 54
            shown = f"{Decimal(value.numerator) / value.denominator:,.6f}"
        return shown if Fraction(shown.replace(",", "")) == value else "≈ " + shown
    return f"{value:,}"


def _result(rows, operation, grouped):
    if not rows:
        st.info("No data rows to group.")
        return
    table = []
    for row in rows:
        item = {}
        if grouped:
            item["Group"] = row.label if row.label is not None else ""
            item["Empty key"] = row.label is None
        item["Rows"] = row.rows
        if operation is not Operation.COUNT:
            item.update(Valid=row.valid, Empty=row.empty, Invalid=row.invalid)
            item[operation.value] = _display(row.value)
        table.append(item)
    st.caption(
        f"Full file · {sum(row.rows for row in rows):,} rows · {len(rows):,} result(s) · source order"
    )
    st.dataframe(pd.DataFrame(table), hide_index=True, width="stretch")
    if operation is not Operation.COUNT:
        invalid = sum(row.invalid for row in rows)
        empty = sum(row.empty for row in rows)
        if invalid or empty:
            st.warning(
                f"Excluded from the measure · {empty:,} empty and {invalid:,} invalid values. Groups with no valid numbers are unavailable."
            )


def _calculation(profile, prefix):
    state = st.session_state
    st.subheader("Calculate across all rows")
    st.caption(
        "Up to 120 groups, including empty keys. Larger breakdowns stop without returning partial results."
    )
    a, b, c = st.columns(3)
    columns = profile.columns
    operation = a.selectbox(
        "Calculation", list(Operation), format_func=str, key=prefix + "op"
    )
    group = b.selectbox(
        "Group by",
        [None, *range(len(columns))],
        format_func=lambda i: "All rows" if i is None else f"{i + 1} · {columns[i]}",
        key=prefix + "group",
    )
    measure = None
    if operation is not Operation.COUNT:
        measure = c.selectbox(
            "Numeric measure",
            range(len(columns)),
            index=None,
            format_func=lambda i: f"{i + 1} · {columns[i]}",
            key=prefix + "value",
        )
        st.caption(
            "Choose a measure, not an identifier. Plain signed decimals only, up to 24 integer and 12 fractional digits. Sums are exact. Averages use valid rows and show six decimals (≈ when rounded)."
        )
    else:
        c.caption("Row count includes repeats and rows with empty fields.")
    selection = (operation, group, measure)
    if state.get("csv_selection") != selection:
        state.pop("csv_result", None)
        state.csv_selection = selection
    if st.button(
        "Run calculation",
        type="primary",
        disabled=operation is not Operation.COUNT and measure is None,
    ):
        state.pop("csv_result", None)
        try:
            with st.spinner("Scanning the full CSV…"):
                state.csv_result = calculate(
                    profile, operation, group=group, measure=measure
                )
        except IngestionError as error:
            if error.code in {"path", "stale"}:
                st.rerun()
            st.error(str(error))
    if "csv_result" in state:
        _result(state.csv_result, operation, group is not None)


def workspace(profile: Profile, generation: int):
    prefix = f"csv-{generation}-"
    st.subheader("Large CSV · Full-file analysis")
    st.text(profile.source.name)
    st.caption(
        "Local session only · Each calculation reads all records. No upload, model access, filters or joins."
    )
    a, b, c, d = st.columns(4)
    a.metric("Source rows", f"{profile.rows:,}")
    b.metric("Columns", len(profile.columns))
    c.metric("Empty cells", f"{sum(profile.empty):,}")
    d.metric(
        "File size",
        f"{profile.source.size / 1024**2:,.2f} MiB"
        if profile.source.size >= 10240
        else f"{profile.source.size:,} B",
    )
    if not profile.rows:
        st.info("This CSV has headers only. Empty percentages are unavailable.")
    else:
        _calculation(profile, prefix)
    st.divider()
    st.subheader("Column quality")
    st.caption(
        "Full file · Only empty fields count as missing. Spaces, zero and literal NA are text."
    )
    table = pd.DataFrame(
        {
            "Column": profile.columns,
            "Present": [profile.rows - n for n in profile.empty],
            "Empty": profile.empty,
            "Empty %": profile.empty_pct,
        }
    )
    st.dataframe(
        table,
        hide_index=True,
        width="stretch",
        column_config={"Empty %": st.column_config.NumberColumn(format="%.3f%%")},
    )
    if profile.preview and st.toggle("Show text preview", key=prefix + "preview"):
        width = len(profile.preview[0])
        st.caption(
            f"Preview only · First {len(profile.preview)} rows and {width} columns. Values shortened to 120 characters."
        )
        st.dataframe(
            pd.DataFrame(
                profile.preview,
                columns=[
                    f"{i + 1} · {name}"
                    for i, name in enumerate(profile.columns[:width])
                ],
            ),
            hide_index=True,
            width="stretch",
        )
    st.caption(
        "Return to sample data or a standard upload to use Ask Data, Planning and Reports."
    )
