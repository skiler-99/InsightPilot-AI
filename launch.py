"""Start the local Streamlit workspace with the selected Python interpreter."""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8501)
    parser.add_argument(
        "--local-csv-dir",
        metavar="FOLDER",
        help="Allow direct CSV files in one trusted local folder on this launch.",
    )
    args = parser.parse_args()
    if not 1024 <= args.port <= 65535:
        parser.error("Choose a port between 1024 and 65535.")
    env = os.environ.copy()
    env.pop("INSIGHTPILOT_CSV_SCOPE", None)
    if args.local_csv_dir is not None:
        from insightpilot.ingestion import IngestionError
        from insightpilot.ingestion.local_csv import Folder

        try:
            folder = Folder.approve(args.local_csv_dir)
            folder.choices()
        except IngestionError as error:
            parser.error(str(error))
        env["INSIGHTPILOT_CSV_SCOPE"] = json.dumps([str(folder.path), *folder.identity])
    try:
        return subprocess.call(
            [
                sys.executable,
                "-m",
                "streamlit",
                "run",
                "app.py",
                "--server.address=127.0.0.1",
                f"--server.port={args.port}",
                "--browser.gatherUsageStats=false",
                "--server.headless=true",
            ],
            cwd=Path(__file__).resolve().parent,
            env=env,
        )
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
