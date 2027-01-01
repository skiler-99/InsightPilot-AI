"""Print a machine-readable report. Failure is a nonzero process status."""

import json

from . import evaluate_suite


def main():
    report = evaluate_suite()
    print(json.dumps(report, indent=2, allow_nan=False))
    return int(report["passed"] != report["total"])


if __name__ == "__main__":
    raise SystemExit(main())
