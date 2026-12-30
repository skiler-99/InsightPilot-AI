"""Run explicitly with a clean regular installation, outside pytest."""

import sysconfig
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory

import pyarrow as pa
import pyarrow.parquet as pq
from openpyxl import Workbook

import insightpilot.ingestion as ingestion
from insightpilot.analytics import profile
from insightpilot.dashboard.ui import main as dashboard


def main() -> None:
    source = Path(ingestion.__file__).resolve()
    assert source.is_relative_to(Path(sysconfig.get_path("purelib")).resolve())
    assert find_spec("pytest") is None and find_spec("ruff") is None
    assert callable(dashboard)
    print("Regular import:", source)

    with TemporaryDirectory() as folder:
        root = Path(folder)
        (root / "sample.csv").write_bytes(b"id,value\n00042,NA\n")
        book = Workbook()
        book.active.append(["id", "value"])
        book.active.append(["00042", "NA"])
        book.save(root / "sample.xlsx")
        book.close()
        pq.write_table(
            pa.table({"id": ["00042"], "value": ["NA"]}), root / "sample.parquet"
        )
        for kind in ("csv", "xlsx", "parquet"):
            result = ingestion.load_table(root / f"sample.{kind}")
            assert result.format == kind
            assert result.shape == (1, 2)
            assert result.columns == ("id", "value")
            assert result.data.iloc[0].tolist() == ["00042", "NA"]
            assert profile(result.data).missing_cells == 0
            print(kind, result.shape, "passed")


if __name__ == "__main__":
    main()
