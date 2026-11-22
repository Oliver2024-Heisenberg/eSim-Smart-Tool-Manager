# eSim Smart Tool Manager

**FOSSEE Winter Internship 2026 · eSim Screening Task 5 – Automated Tool Manager**
Author: Oliver Antony F · B.Tech IT, Puducherry Technological University

## Problem

eSim depends on external tools such as **KiCad** (schematics and PCB) and **ngspice** (simulation). Users often install them by hand, end up with the wrong versions, or don't know a dependency is missing, and then eSim fails. This project automates the setup.

## Features

| # | Feature | How it works |
|---|---------|--------------|
| 1 | **Tool detection and version checking** | Searches PATH and then the default Windows install folders (Program Files and the per-user AppData folder), then runs each tool's version command |
| 2 | **Automated installation** | Installs missing tools through the Windows Package Manager (`winget`). Gives the official download link when no package exists (ngspice) |
| 3 | **Update checking** | Runs `winget upgrade` and reports which managed tools have updates |
| 4 | **Dependency checking** | Checks the minimum Python version and the required Python packages (pip, numpy, matplotlib, PyQt5). Offers to install missing packages with pip |
| 5 | **Logging** | Every action is written to `logs/tool_manager.log` with a timestamp, and the log can be viewed from the menu |
| 6 | **Status report** | Exports the current system status to `logs/report.json` |

## Requirements

- Windows 10/11 with `winget` (included in current Windows versions)
- Python 3.8 or newer
- No third-party Python packages: only the standard library (`shutil`, `subprocess`, `glob`, `logging`, `json`, `importlib`)

## How to run

```powershell
git clone <repository-url>
cd eSim-Smart-Tool-Manager
python main.py
```

Menu:

```
1. Check installed tools and versions
2. Install a missing tool
3. Check for updates
4. Check Python dependencies
5. Save status report (JSON)
6. View logs
0. Exit
```

## Design

- **`TOOLS` registry**: each tool is described by data (its commands, search paths, version arguments and winget ID). Adding a new tool means adding one entry, with no new code.
- **`find_executable()`**: looks on PATH first (`shutil.which`), then in the default install folders. This matters because KiCad does not add itself to PATH on Windows.
- **`get_version()`**: tries each version argument in turn, with a timeout so a hanging tool can't freeze the manager.
- **`run_winget()`**: one wrapper for all package-manager calls. It handles a missing winget and timeouts.
- **Logging**: Python's `logging` module writes to `logs/tool_manager.log`.

## Testing

Tested on Windows 11 (ARM64) with Python 3.15.2 and Git 2.56.1:

1. Initial scan: Python and Git detected; KiCad and ngspice not detected.
2. Installed KiCad with winget (`KiCad.KiCad`). It installed successfully (version 10.0.8, per-user install).
3. The first version of the scanner missed KiCad because the per-user install goes to `%LOCALAPPDATA%\Programs\KiCad` and does not add itself to PATH. Fixed by adding that folder to the search paths.
4. Re-scan: KiCad 10.0.8 detected. The log file shows the change from "not detected" to "detected".
5. Update check, dependency check, JSON report and log viewer all tested.

Screenshots are in the `screenshots/` folder.

## Limitations and future work

- ngspice has no official winget package, so the tool points to the manual download.
- Linux support (apt or dnf) could be added through the same `TOOLS` registry.
- A graphical interface (PyQt5) could be built on top of the same functions.