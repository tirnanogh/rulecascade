"""The example notebook is the use case the code is built for, so it runs as a test."""

import subprocess
import sys
from pathlib import Path

NOTEBOOK = Path(__file__).parent.parent / "examples" / "retention.ipynb"


def test_example_notebook_runs_from_start_to_finish(tmp_path: Path) -> None:
    """Any cell that raises fails the test. The executed copy goes to a temporary folder."""

    # Run it from its own folder, like a reader would, so it finds its YAML and CSV.
    done = subprocess.run(
        [sys.executable, "-m", "nbconvert", "--to", "notebook", "--execute",
         "--output-dir", str(tmp_path), NOTEBOOK.name],
        cwd=NOTEBOOK.parent, capture_output=True, text=True,
    )
    assert done.returncode == 0, done.stderr
