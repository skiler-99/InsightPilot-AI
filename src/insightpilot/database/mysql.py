"""Optional trusted-host adapter for a fixed deployment view. No UI connection."""

from collections.abc import Callable
from contextlib import closing
from typing import Any

import pandas as pd

from insightpilot.ai.intent import QuestionError
from insightpilot.ingestion._common import MAX_ROWS


def read_approved_orders(connect: Callable[[], Any]) -> pd.DataFrame:
    """Require a trusted MySQL Connector/Python factory with SELECT-only grants.

    The deployment owns the connection, TLS, credentials, field types and view.
    A caller cannot select the database, view, columns or supply SQL text.
    """
    sql = (
        "SELECT /*+ MAX_EXECUTION_TIME(5000) */ order_id, order_date, region, revenue "
        "FROM insightpilot_reporting.approved_orders LIMIT %s"
    )
    try:
        with closing(connect()) as db:
            db.start_transaction(readonly=True)
            try:
                with closing(db.cursor()) as cursor:
                    cursor.execute(sql, (MAX_ROWS + 1,))
                    rows = cursor.fetchmany(MAX_ROWS + 1)
            finally:
                db.rollback()
    except Exception:
        # Third-party DB-API errors can contain connection details. Propagate a safe failure.
        raise QuestionError(
            "Approved MySQL read unavailable. Check the read-only deployment."
        ) from None
    if len(rows) > MAX_ROWS:
        raise QuestionError("Approved view exceeds the local row budget.")
    return pd.DataFrame(rows, columns=["Order ID", "Order date", "Region", "Revenue"])
