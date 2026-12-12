"""Install or download the Python dependencies from the repository root."""
import argparse
from pathlib import Path
import os
import subprocess
import sys
import venv

ROOT = Path(__file__).resolve().parents[1]
ENV = ROOT / ".venv"
PYTHON = ENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
WHEELS = ROOT / "wheelhouse"


def run(*args):
    subprocess.run([str(PYTHON), *args], cwd=ROOT, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--m1-only", action="store_true", help="Use NumPy alone for M1")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--download", action="store_true", help="Save wheels in wheelhouse/ and exit")
    mode.add_argument("--offline", action="store_true", help="Install only from wheelhouse/")
    mode.add_argument("--check", action="store_true", help="Retest an existing installation without pip")
    args = parser.parse_args()
    if sys.version_info < (3, 10):
        parser.error("Use Python 3.10 or newer. Python 3.12 is recommended.")
    if not PYTHON.exists():
        if args.check:
            parser.error("Run setup first to create .venv")
        if ENV.exists():
            parser.error("Incomplete or foreign .venv. Rename it and retry.")
        venv.create(ENV, with_pip=True)
    run("-c", "import sys; assert sys.version_info >= (3,10), 'Replace outdated .venv'; print(sys.executable)")
    deps = ["numpy"] if args.m1_only else ["-r", "requirements.txt"]
    if args.download:
        run("-m", "pip", "download", "--only-binary=:all:", "-d", str(WHEELS), *deps)
        return
    if not args.check:
        source = ["--no-index", "--find-links", str(WHEELS)] if args.offline else []
        run("-m", "pip", "install", "--only-binary=:all:", *source, *deps)
        run("-m", "pip", "check")
    if not args.m1_only:
        run("-c", "import numpy, soar_sml")
        run("-m", "unittest", "discover", "-s", "tests", "-v")
    for model in (["m1"] if args.m1_only else ["m1", "m2", "m3"]):
        run("tests/check_scenarios.py", model)
    print("Python checks passed. Next, build pioneer_bridge in Webots (see README.md).")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as exc:
        sys.exit(exc.returncode)
