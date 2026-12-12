"""
Run every case of probe_cleanup_during_notch.py in its own process with the GIL off, and write one run file.

Usage (from the repository root):
    .venv_new/Scripts/python.exe context_compass/artifacts/cleanup_during_notch_20261212/probes/run_probe_cleanup_during_notch.py

Each case gets a fresh interpreter (`-X gil=0`, PYTHON_GIL=0), so no world state crosses cases. The run file is
written beside the probes, under ../runs/, named for the installed melder version.
"""
import os
import pathlib
import subprocess
import sys

from melder.__version__ import __version__


def main() -> None:
    """Run the four cases and write their combined output to the run file."""
    here = pathlib.Path(__file__).resolve().parent
    probe = here / "probe_cleanup_during_notch.py"
    runs = here.parent / "runs"
    runs.mkdir(exist_ok=True)
    target = runs / f"probe_cleanup_during_notch_{__version__.replace('.', '_')}.txt"
    env = dict(os.environ, PYTHON_GIL="0")
    chunks = []
    for case in ("broken", "broken_borrower", "sound", "sound_borrower"):
        completed = subprocess.run(
            [sys.executable, "-X", "gil=0", str(probe), case],
            capture_output=True, text=True, encoding="utf-8", env=env, timeout=600,
        )
        chunks.append(completed.stdout)
        if completed.stderr.strip():
            chunks.append(f"--- stderr ({case})\n{completed.stderr}")
        chunks.append(f"--- exit code ({case}): {completed.returncode}\n")
    text = f"melder {__version__}\n" + "\n".join(chunks)
    target.write_text(text, encoding="utf-8")
    print(text)
    print(f"written: {target}")


if __name__ == "__main__":
    main()
