# Install the project

[Return to the first trial](../README.md#watch-your-first-trial)

Download and extract the repository or clone it with Git. Use a writable local directory. Run project commands from the directory containing `run_webots.py`. The Python environment is separate from the simulator. Webots runs a C controller, so you do not need to configure a Webots Python controller, install Java, start a Soar debugger or retrain the supplied habit.

Use [Webots R2025a](https://github.com/cyberbotics/webots/releases/tag/R2025a) to match the world and its remote assets. Allow network access to raw.githubusercontent.com on first load. Use standard CPython 3.12 for the tested Python version. The project requires Python 3.10 or newer. [Soar SML 9.6.5](https://pypi.org/project/soar-sml/9.6.5/#files) provides platform-specific binaries.

## Ubuntu 24.04 on x86-64

Install the prerequisites, then download the amd64 Debian package from the Webots link above. Adjust the path if your browser used a different filename.

```bash
sudo apt update
sudo apt install git python3 python3-venv build-essential
sudo apt install "$HOME/Downloads/webots_2025a_amd64.deb"
python3 scripts/setup.py
source .venv/bin/activate
webots --mode=pause webots/worlds/WORLD1.wbt
```

Use a second terminal if the last command occupies the first. Activate the environment in each new terminal. For other Linux distributions, install Python with venv and pip, GCC, GNU Make and the compatible Webots Linux distribution. Use the desktop launcher if Webots is outside PATH.

## Windows 10 or 11 on x64

1. Install [Python 3.12 for Windows](https://www.python.org/downloads/windows/) with pip and the Python launcher. Install [Git for Windows](https://git-scm.com/download/win) if you will clone or push.
2. Run the Windows installer for Webots R2025a. Use its bundled build tools through the Webots editor. Keep Python and Webots on the same Windows host.
3. Open PowerShell in the extracted project directory.

```powershell
py -3.12 scripts/setup.py
.\.venv\Scripts\Activate.ps1
```

If the launcher is missing, check `python --version` and use `python scripts/setup.py` with Python 3.12. If script execution is restricted, skip activation and replace `python` in subsequent commands with `.\.venv\Scripts\python.exe`. You can also use Command Prompt and run `.venv\Scripts\activate.bat`.

Open Webots from Start, choose **File → Open World**, then select `webots/worlds/WORLD1.wbt`. Follow the [rebuild and first trial](../README.md#watch-your-first-trial). The Makefile links Winsock on Windows. Use manual trials here. The batch launcher requires POSIX process groups.

## macOS on Apple Silicon or Intel

Install the Xcode command line tools and wait for installation to finish.

```bash
xcode-select --install
```

Install [Python 3.12 for macOS](https://www.python.org/downloads/macos/) and open the Webots R2025a disk image. Drag Webots to Applications. Use the same CPU architecture for Python and its packages.

```bash
python3.12 scripts/setup.py
source .venv/bin/activate
open -a Webots "$PWD/webots/worlds/WORLD1.wbt"
```

Pause and follow the [rebuild and first trial](../README.md#watch-your-first-trial). If port 5000 is occupied, see the alternate port instructions below. Start with manual trials on macOS.

## Download Python packages in advance

Run this on a connected computer with the same OS, CPU architecture and Python version as the destination. On Windows substitute `py -3.12` for `python3`.

```bash
python3 scripts/setup.py --download
```

Copy the resulting `wheelhouse/` directory alongside `requirements.txt` on the destination, then run the following command. Virtual environments are machine-specific. Leave the original .venv on the source computer.

```bash
python3 scripts/setup.py --offline
```

This covers Python dependencies only. Webots and its world assets need separate installation and caching. For reproducibility, retain the wheelhouse with the experiment archive and record the Git commit. NumPy is unpinned in the supplied requirements.

## Optional paths and diagnostics

- **M1 only** — Run `python3 scripts/setup.py --m1-only` to install NumPy and check the six M1 conditions without Soar. Rerun normal setup to enable M2 and M3.
- **Retest** — In an activated terminal run `python scripts/setup.py --check`. To retest only M1, append `--m1-only`.
- **Historical gridworld analysis** — With the environment activated, run `python -m pip install scipy pandas matplotlib tabulate` and follow the relevant model README.
- **Missing package or DLL** — Check `python -c "import sys, platform; print(sys.executable, platform.machine())"`. Use a supported Python and architecture. Rename any environment copied from another machine and rerun setup.
- **Missing Makefile.include** — Build inside Webots. For Linux terminal builds set `WEBOTS_HOME` to the directory containing `resources/Makefile.include`, then run `make -C webots/controllers/pioneer_bridge`.
- **No connection** — Check both programs are on the same machine and port. Stop any old server with Ctrl+C, start a fresh trial with a new output folder, wait for READY and reset the world. An interrupted server may still write a summary.
- **Port conflict** — Add `--port 5001` to the Python trial. Quit Webots completely and launch it from a second terminal with the matching environment. Choose another free port if necessary.

| System | Launch on port 5001 from the project root |
| --- | --- |
| Linux | `WEBOTS_BRIDGE_PORT=5001 webots --mode=pause webots/worlds/WORLD1.wbt` |
| macOS | `WEBOTS_BRIDGE_PORT=5001 /Applications/Webots.app/Contents/MacOS/webots --mode=pause webots/worlds/WORLD1.wbt` |
| PowerShell | Run `$env:WEBOTS_BRIDGE_PORT="5001"` then `& "C:\Program Files\Webots\msys64\mingw64\bin\webots.exe" --mode=pause webots/worlds/WORLD1.wbt`. Adjust the executable path to match your installation. |

See the [Webots user guide](https://cyberbotics.com/doc/guide/index) for installation and compiler troubleshooting.
