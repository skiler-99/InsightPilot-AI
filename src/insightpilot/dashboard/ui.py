"""Streamlit session controls and views. Only static branding uses HTML."""

from decimal import Decimal

import pandas as pd
import streamlit as st

from insightpilot.ai.providers import Source
from insightpilot.analytics import Interpretation, interpret, is_identifier, profile
from insightpilot.analytics.explore import fields_for, filter_rows, quality_json
from insightpilot.ingestion import IngestionError, ReaderUnavailableError
from insightpilot.ingestion._excel import worksheet_names
from insightpilot.reporting import Selection

from .ask import ask_data
from .brand import BRAND, WELCOME
from .charts import explore, missingness
from .context import clear_answers, session_panel, show_history
from .data import read_upload, sample_orders, upload_format
from .investigate import investigation_view
from .knowledge import knowledge
from .local_csv import choose, configured_folder, workspace
from .local_csv import current as csv_current
from .monitor import automatic_check, reset_monitor
from .planning import planning
from .reports import reports


def _replace(frame=None, title=None, origin=Source.UPLOAD):
    state = st.session_state
    reset_monitor(keep_rule=frame is not None)
    clear_answers()
    for key in ("large_profile", "csv_choices", "csv_result", "csv_selection"):
        state.pop(key, None)
    state.pop("ask_scope", None)
    state.pop("ask_context", None)
    state.pop("documents", None)
    state.pop("evidence", None)
    state.origin = origin
    state.generation = state.get("generation", 0) + 1
    state.source = frame
    state.title = title
    state.views = {}
    state.revision = 0
    state.filter_version = 0


def _sample():
    _replace(sample_orders(), "Sample orders", Source.SAMPLE)


def _upload():
    key = str(st.session_state.get("generation", 0))
    upload = st.file_uploader(
        "Local file",
        type=["csv", "xlsx", "parquet"],
        key="file" + key,
        max_upload_size=8,
    )
    st.caption(
        "CSV, XLSX or Parquet · 8 MiB per file · 50,000 rows · 256 columns · 500,000 cells. Split larger exports first."
    )
    if upload is None:
        return
    try:
        kind = upload_format(upload.name, upload.size)
        content = upload.getvalue()
        upload_format(upload.name, len(content))
        delimiter, sheet = ",", None
        if kind == "csv":
            options = {"Comma": ",", "Semicolon": ";", "Tab": "\t", "Pipe": "|"}
            delimiter = options[
                st.selectbox("Delimiter", list(options), key="sep" + upload.file_id)
            ]
        if kind == "xlsx":
            sheets = worksheet_names(content)
            if not sheets:
                raise IngestionError("sheet", "Choose a workbook with a worksheet.")
            sheet = st.selectbox("Worksheet", sheets, key="sheet" + upload.file_id)
        if st.button("Load file", type="primary", key="load" + key, width="stretch"):
            result = read_upload(upload.name, content, delimiter=delimiter, sheet=sheet)
            _replace(result.data, f"{kind.upper()} table")
            st.rerun()
    except IngestionError as error:
        st.error(str(error))
    except (ReaderUnavailableError, ImportError):
        st.error("A file reader is unavailable. Reinstall the runtime dependencies.")
    except (RuntimeError, TypeError, AttributeError):
        st.error(
            "The reader could not finish. Check the installation or try a fresh export."
        )


def _large_picker(folder):
    st.subheader("Large local CSV")
    st.caption(
        "Approved folder only · UTF-8, comma-separated · 128 MiB · 1,250,000 rows · 64 columns · 25 million cells."
    )
    choose(folder, _replace)


def _welcome(folder):
    st.html(WELCOME)
    left, right = st.columns(2, gap="medium")
    with left.container(border=True):
        st.subheader("Try sample orders")
        st.write(
            "Explore six weeks of synthetic orders with revenue, regions, dates and a few data quality issues."
        )
        st.caption("170 rows  ·  8 columns  ·  No file required")
        st.button("Load sample data", on_click=_sample, type="primary", width="stretch")
    with right.container(border=True):
        st.subheader("Open your own data")
        _upload()
    st.caption(
        "Files are processed locally in this session. Use trusted exports. The dashboard does not clean or overwrite the source."
    )
    if folder:
        with st.container(border=True):
            _large_picker(folder)


def _display(value):
    if isinstance(value, bytes):
        return f"[{len(value):,} bytes]"
    if pd.isna(value):
        return "—"
    text = str(value)
    return text if len(text) <= 120 else text[:119] + "…"


def _preview(frame):
    preview = frame.iloc[:25, :12].map(_display)
    preview.columns = [
        f"{i} · {_display(name)}" for i, name in enumerate(preview.columns, 1)
    ]
    st.caption(
        f"Source preview · {len(preview)} of {len(frame):,} rows · {len(preview.columns)} of {len(frame.columns)} columns. Text shortened at 120 characters. — means missing."
    )
    st.dataframe(preview, hide_index=True, width="stretch", height="auto")


def _change_views(views):
    state = st.session_state
    clear_answers()
    state.pop("ask_context", None)
    state.views = views
    state.revision += 1
    state.filter_version += 1
    st.rerun()


def _conversions(frame, prefix):
    views = st.session_state.views
    candidates = [
        name
        for name, col in frame.items()
        if not is_identifier(name)
        and len(col.dropna())
        and all(isinstance(v, str) for v in col.dropna())
    ]
    if not candidates:
        return
    with st.expander("Interpret text columns"):
        st.caption(
            "Counts use the whole source. Preview shows the first 8 rows. Changing interpretations resets filters and chart choices for this session."
        )
        if views:
            st.text(
                "Applied · "
                + ", ".join(f"{_display(n)} → {v.kind}" for n, v in views.items())
            )
            if st.button("Reset interpretations", key=prefix + "uninterpret"):
                _change_views({})
        left, right = st.columns(2)
        name = left.selectbox(
            "Text column", candidates, index=None, key=prefix + "column"
        )
        kind = right.selectbox("Interpret as", ["Numeric", "Date"], key=prefix + "kind")
        st.caption(
            "Use decimal numbers without leading zeros or ISO dates (YYYY-MM-DD). Keep identifiers as text. Unsupported values are excluded from calculations."
        )
        if name is None:
            return
        view = interpret(frame[name], kind.lower())
        failed = int(view.failed.sum())
        valid = int(view.values.notna().sum())
        st.text(
            f"{valid:,} valid · {failed:,} conversion failures · {frame[name].isna().sum():,} originally missing"
        )
        st.dataframe(
            pd.DataFrame(
                {
                    "Original": frame[name].head(8).map(_display),
                    "Preview": view.values.head(8).map(_display),
                    "Status": [
                        "Failed" if bad else "Missing" if pd.isna(v) else "Valid"
                        for bad, v in zip(
                            view.failed.head(8), view.values.head(8), strict=True
                        )
                    ],
                }
            ),
            hide_index=True,
        )
        if failed:
            st.warning(
                "Failed conversions remain in the source and count separately from missing cells."
            )
        if st.button(
            "Confirm interpretation", disabled=not valid, key=prefix + "confirm"
        ):
            _change_views({**views, name: view})


def _reset_filters():
    st.session_state.filter_version += 1
    clear_answers()


def _filters(frame, fields, prefix):
    category = numeric = dates = None
    active = []
    descriptors = []
    st.subheader("Filters")
    if fields.categories:
        name = st.selectbox(
            "Category field", list(fields.categories), key=prefix + "category"
        )
        series = fields.categories[name]
        options = sorted(series.dropna().unique().tolist(), key=str)
        picked = st.multiselect(
            "Categories",
            options,
            key=prefix + "choices" + str(frame.columns.get_loc(name)),
            placeholder="All categories",
        )
        if picked:
            category = series, picked
            descriptors.append(
                Selection("category", int(frame.columns.get_loc(name)) + 1, len(picked))
            )
            active.append(f"{_display(name)} in " + ", ".join(sorted(map(str, picked))))
    if fields.numbers:
        name = st.selectbox(
            "Numeric field", list(fields.numbers), key=prefix + "numeric"
        )
        col = str(frame.columns.get_loc(name))
        a, b = st.columns(2)
        lo = a.number_input(
            "Minimum", value=None, key=prefix + "min" + col, placeholder="Any"
        )
        hi = b.number_input(
            "Maximum", value=None, key=prefix + "max" + col, placeholder="Any"
        )
        if lo is not None or hi is not None:
            descriptors.append(
                Selection(
                    "numeric", int(col) + 1, int(lo is not None) + int(hi is not None)
                )
            )
            numeric = (
                fields.numbers[name],
                Decimal(str(lo)) if lo is not None else None,
                Decimal(str(hi)) if hi is not None else None,
            )
            active.append(
                f"{_display(name)} from {lo if lo is not None else 'any'} to {hi if hi is not None else 'any'}"
            )
    if fields.dates:
        name = st.selectbox("Date field", list(fields.dates), key=prefix + "date")
        series = fields.dates[name]
        valid = series.dropna().tolist()
        # Initialize the empty range only once. Streamlit restores its tuple from
        # state when no explicit default is supplied on subsequent reruns.
        range_key = prefix + "range" + str(frame.columns.get_loc(name))
        bounds = st.date_input(
            "Inclusive date range",
            **({} if range_key in st.session_state else {"value": ()}),
            min_value=min(valid),
            max_value=max(valid),
            key=range_key,
        )
        if len(bounds) == 2:
            descriptors.append(
                Selection("date", int(frame.columns.get_loc(name)) + 1, 2)
            )
            dates = series, *bounds
            active.append(f"{_display(name)} from {bounds[0]} to {bounds[1]}")
        elif bounds:
            st.caption("Select an end date to apply this range.")
    if not (fields.categories or fields.dates or fields.numbers):
        st.caption(
            "No filterable columns. Interpret eligible text or choose another dataset."
        )
    st.button(
        "Reset filters", width="stretch", key=prefix + "reset", on_click=_reset_filters
    )
    return (
        filter_rows(frame.index, category=category, numeric=numeric, dates=dates),
        active,
        tuple(descriptors),
    )


def _kpis(report):
    cols = st.columns(4)
    cols[0].metric("Rows", f"{report.rows:,}")
    cols[1].metric("Columns", f"{report.columns:,}")
    pct = f"{100 * report.missing_cells / report.cells:.2f}%" if report.cells else "—"
    cols[2].metric("Missing cells", pct)
    cols[3].metric("Duplicate rows", f"{report.duplicate_rows:,}")
    st.caption(
        f"{report.missing_cells:,} missing of {report.cells:,} source cells · {report.rows_with_missing:,} of {report.rows:,} rows have gaps · Duplicates count repeats after the first."
    )


def _quality(report):
    st.subheader("Missing values")
    missingness(report)
    st.subheader("Column quality")
    st.caption(
        "Source values before interpretation. Missing % uses filtered rows as the denominator. Click a column header to sort."
    )
    rows = [
        {
            "Column": _display(c.name),
            "Dtype": c.dtype,
            "Non-null": c.non_null,
            "Missing": c.missing,
            "Missing %": round(c.missing_pct, 2) if c.missing_pct is not None else None,
            "Distinct non-null": c.distinct,
            "Constant": c.constant,
            "All missing": c.all_missing,
            "Parse failures": c.failures,
        }
        for c in report.summaries
    ]
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")


def _summary(report):
    stats = []
    for col in report.summaries:
        if (numbers := col.numeric) is None or is_identifier(col.name):
            continue
        row = {
            "Measure": _display(col.name),
            "Count": numbers.count,
            "Non-finite": numbers.nonfinite,
        }
        for label, value in (
            ("Min", numbers.minimum),
            ("Q1", numbers.q1),
            ("Median", numbers.median),
            ("Q3", numbers.q3),
            ("Max", numbers.maximum),
            ("Mean", numbers.mean),
        ):
            row[label] = format(value, ".12g") if value is not None else "—"
        stats.append(row)
    st.subheader("Numeric summary")
    if stats:
        st.caption(
            "Finite values only · up to 12 significant digits · — means unavailable."
        )
        st.dataframe(pd.DataFrame(stats), hide_index=True, width="stretch")
    else:
        st.info("No numeric measures. Use Interpret text columns for numeric CSV data.")


def main():
    state = st.session_state
    st.html(BRAND)
    folder = configured_folder()
    large = state.get("large_profile")
    if large and not csv_current(folder, large):
        _replace()
        large = None
        st.warning(
            "The local CSV changed or is unavailable. Results cleared. Choose the file again."
        )
    frame = state.get("source")
    if frame is None and large is None:
        _welcome(folder)
        return

    prefix = f"{state.generation}-{state.revision}-"
    with st.sidebar:
        if large:
            st.subheader("Large CSV")
            st.caption("Full-file counts and calculations · Local only")
        else:
            st.subheader(state.title)
            st.caption(f"{len(frame):,} source rows · {len(frame.columns)} columns")
        with st.expander("Replace dataset"):
            _upload()
            st.button("Load sample data", on_click=_sample, width="stretch")
        st.button("Clear dataset", on_click=_replace, width="stretch")
        st.divider()
        if folder:
            with st.expander("Select local CSV", expanded=large is not None):
                _large_picker(folder)
        if not large:
            fields = fields_for(frame, state.views)
            mask, active, descriptors = _filters(
                frame, fields, prefix + str(state.filter_version)
            )
    if large:
        workspace(large, state.generation)
        return
    current = frame.loc[mask]
    views = {
        name: Interpretation(v.kind, v.values[mask], v.failed[mask])
        for name, v in state.views.items()
    }
    report = profile(current, views)
    view = st.container(key="navigation").radio(
        "View",
        [
            "Overview",
            "Data Quality",
            "Explore",
            "Ask Data",
            "Knowledge",
            "Investigate",
            "Planning",
            "Reports",
        ],
        horizontal=True,
        label_visibility="collapsed",
        key=prefix + "page",
    )
    scope = (
        prefix,
        state.filter_version,
        tuple(active),
        mask.to_numpy(dtype=bool).tobytes(),
    )
    if state.get("ask_scope") != scope:
        clear_answers()
        state.ask_scope = scope
    session_panel(view, prefix, len(current))
    if active:
        st.text("Active filters · " + "   |   ".join(active))
    else:
        st.caption("All rows · No filters applied")
    with st.container(key="summary"):
        _kpis(report)
    if views:
        st.text(
            "Session interpretations · "
            + ", ".join(
                f"{_display(c.name)} ({views[c.name].kind}, {c.failures} failed)"
                for c in report.summaries
                if c.name in views
            )
        )
    _conversions(frame, prefix)
    if not report.rows:
        st.info(
            "No matching rows. Reset filters to see all rows."
            if len(frame)
            else "This table has headers but no data rows."
        )
    if view == "Overview":
        if report.rows:
            _summary(report)
            st.subheader("Data preview")
            _preview(current)
    elif view == "Data Quality":
        _quality(report)
    elif view == "Ask Data":
        ask_data(frame, current, fields, report, active, prefix)
    elif view == "Knowledge":
        knowledge(prefix)
    elif view == "Investigate":
        investigation_view(frame, current, fields, active)
    elif view == "Planning":
        planning(frame, current, fields, prefix)
    elif view == "Reports":
        reports(frame, current, fields, views, descriptors)
    elif report.rows:
        explore(fields, mask, prefix)
    if view in ("Ask Data", "Knowledge", "Investigate"):
        show_history()
    if view != "Planning" or state.get(prefix + "tool") != "Alerts":
        automatic_check(frame, current, fields)
    if view == "Reports":
        return
    st.divider()
    st.download_button(
        "Download quality summary (JSON)",
        quality_json(report),
        file_name="quality-summary.json",
        mime="application/json",
        on_click="ignore",
    )
    st.caption(
        "Filtered counts by column position only. No source records or column names are exported."
    )
