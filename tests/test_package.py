"""Validate the installed distribution and its public import."""

import json
import subprocess
import sys
from importlib.metadata import distribution

import insightpilot


def test_installed_metadata_matches_package():
    installed = distribution("insightpilot")
    assert installed.metadata["Name"] == insightpilot.__name__
    assert installed.version == insightpilot.__version__


def test_isolated_import_outside_checkout(tmp_path):
    result = subprocess.run(
        [
            sys.executable,
            "-I",
            "-c",
            "import json, insightpilot; "
            "print(json.dumps([insightpilot.__file__, insightpilot.__version__]))",
        ],
        cwd=tmp_path,
        check=True,
        capture_output=True,
        text=True,
    )
    assert json.loads(result.stdout) == [
        insightpilot.__file__,
        insightpilot.__version__,
    ]
