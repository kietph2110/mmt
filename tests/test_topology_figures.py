import os
import subprocess
import sys
from pathlib import Path


def test_figure_command_exports_three_pdfs(tmp_path: Path) -> None:
    output = tmp_path / "figures"
    result = subprocess.run(
        [sys.executable, "-B", "-m", "plots.draw_topologies", "--output-dir", str(output)],
        cwd=Path(__file__).resolve().parents[1],
        env={**os.environ, "MPLCONFIGDIR": str(tmp_path / "matplotlib")},
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0, result.stderr
    assert {path.name for path in output.iterdir()} == {
        "chain.pdf",
        "triangle.pdf",
        "random-seed-7.pdf",
    }
    for path in output.iterdir():
        assert path.read_bytes().startswith(b"%PDF-")
