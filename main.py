"""
eSim Smart Tool Manager
FOSSEE Winter Internship 2026 - eSim Screening Task 5

A command-line tool that detects, version-checks, installs and updates
the external tools eSim depends on (KiCad, ngspice, Python, Git), checks
Python package dependencies, and records every action in a log file.
"""

import glob
import importlib.util
import json
import logging
import os
import shutil
import subprocess
import sys
from datetime import datetime

# ---------------------------------------------------------------- setup
LOG_DIR = "logs"
LOG_FILE = os.path.join(LOG_DIR, "tool_manager.log")
REPORT_FILE = os.path.join(LOG_DIR, "report.json")
os.makedirs(LOG_DIR, exist_ok=True)

logging.basicConfig(
    filename=LOG_FILE,
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
)

# Tools eSim depends on.
#   commands      : executable names to look for on PATH
#   search_paths  : default Windows install locations (used if not on PATH)
#   version_args  : arguments that print the version (tried in order)
#   winget_id     : Windows Package Manager ID (None = manual install)
TOOLS = {
    "Python": {
        "commands": ["python", "py"],
        "search_paths": [],
        "version_args": [["--version"]],
        "winget_id": "Python.Python.3.12",
        "manual_url": "https://www.python.org/downloads/",
    },
    "Git": {
        "commands": ["git"],
        "search_paths": [r"C:\Program Files\Git\cmd\git.exe"],
        "version_args": [["--version"]],
        "winget_id": "Git.Git",
        "manual_url": "https://git-scm.com/downloads",
    },
    "KiCad": {
        "commands": ["kicad-cli"],
        "search_paths": [
            r"C:\Program Files\KiCad\*\bin\kicad-cli.exe",
            r"%LOCALAPPDATA%\Programs\KiCad\*\bin\kicad-cli.exe",
        ],
        "version_args": [["version"], ["--version"]],
        "winget_id": "KiCad.KiCad",
        "manual_url": "https://www.kicad.org/download/",
    },
    "ngspice": {
        "commands": ["ngspice_con", "ngspice"],
        "search_paths": [
            r"C:\Program Files\Spice64\bin\ngspice_con.exe",
            r"C:\Spice64\bin\ngspice_con.exe",
        ],
        "version_args": [["--version"], ["-v"]],
        "winget_id": None,
        "manual_url": "https://ngspice.sourceforge.io/download.html",
    },
}

# Python packages eSim's interface and plotting need.
PYTHON_PACKAGES = ["pip", "numpy", "matplotlib", "PyQt5"]
MIN_PYTHON = (3, 8)


# ---------------------------------------------------------- detection
def find_executable(details):
    """Return the full path of a tool, searching PATH first, then default folders."""
    for command in details["commands"]:
        path = shutil.which(command)
        if path:
            return path
    for pattern in details["search_paths"]:
        matches = sorted(glob.glob(os.path.expandvars(pattern)), reverse=True)  # newest version first
        if matches:
            return matches[0]
    return None


def get_version(path, details):
    """Run the tool's version command and return the first line of output."""
    for args in details["version_args"]:
        try:
            result = subprocess.run(
                [path] + args, capture_output=True, text=True,
                encoding="utf-8", errors="ignore", timeout=15,
            )
            output = (result.stdout or result.stderr).strip()
            if output:
                return output.splitlines()[0]
        except (subprocess.TimeoutExpired, OSError) as error:
            logging.warning("Version check failed for %s: %s", path, error)
    return "Version unavailable"


def check_tool(name):
    details = TOOLS[name]
    path = find_executable(details)
    if path is None:
        logging.info("%s not detected", name)
        return {"name": name, "installed": False, "version": None, "path": None}
    version = get_version(path, details)
    logging.info("%s detected: %s (%s)", name, version, path)
    return {"name": name, "installed": True, "version": version, "path": path}


def scan_tools():
    print("\n================ TOOL STATUS ================")
    results = [check_tool(name) for name in TOOLS]
    for r in results:
        if r["installed"]:
            print(f"[+] {r['name']:<8} {r['version']}")
            print(f"             {r['path']}")
        else:
            print(f"[-] {r['name']:<8} Not detected")
    found = sum(r["installed"] for r in results)
    print("---------------------------------------------")
    print(f"Installed: {found}   Missing: {len(results) - found}")
    print("=============================================\n")
    return results


# ------------------------------------------------------- installation
def run_winget(args):
    """Run a winget command; return (exit_code, output) or (None, message)."""
    try:
        result = subprocess.run(
            ["winget"] + args, capture_output=True, text=True,
            encoding="utf-8", errors="ignore", timeout=1200,
        )
        return result.returncode, result.stdout + result.stderr
    except FileNotFoundError:
        return None, "winget is not available on this computer."
    except subprocess.TimeoutExpired:
        return None, "The winget command timed out."


def install_tool():
    missing = [r["name"] for r in scan_tools() if not r["installed"]]
    if not missing:
        print("All tools are already installed.")
        return

    print("Missing tools:")
    for i, name in enumerate(missing, start=1):
        print(f"{i}. {name}")
    print("0. Cancel")
    choice = input("Choose a tool to install: ").strip()

    if choice == "0":
        return
    if not choice.isdigit() or not 1 <= int(choice) <= len(missing):
        print("Invalid choice.")
        return

    name = missing[int(choice) - 1]
    details = TOOLS[name]

    if details["winget_id"] is None:
        print(f"\n{name} has no winget package. Install it manually from:")
        print(f"  {details['manual_url']}")
        logging.info("Manual installation advised for %s", name)
        return

    print(f"\nInstalling {name} with winget (this can take several minutes)...")
    logging.info("Installing %s (%s)", name, details["winget_id"])
    code, output = run_winget([
        "install", "--id", details["winget_id"], "--exact",
        "--accept-package-agreements", "--accept-source-agreements",
    ])
    if code == 0:
        print(f"{name} installed successfully.")
        logging.info("%s installed successfully", name)
        check_tool(name)
    else:
        print(f"Installation did not complete (code {code}).")
        print(output[-500:])
        logging.error("%s installation failed (code %s): %s", name, code, output[-300:])


def check_updates():
    print("\nChecking for updates with winget...")
    code, output = run_winget(["upgrade", "--accept-source-agreements"])
    if code is None:
        print(output)
        return
    print("\n============== UPDATE STATUS ==============")
    for name, details in TOOLS.items():
        winget_id = details["winget_id"]
        if winget_id is None:
            print(f"[?] {name:<8} Check manually: {details['manual_url']}")
        elif winget_id.lower() in output.lower():
            print(f"[!] {name:<8} Update available  (run: winget upgrade --id {winget_id})")
            logging.info("Update available for %s", name)
        else:
            print(f"[+] {name:<8} Up to date (or not installed)")
    print("===========================================\n")


# --------------------------------------------------- dependency check
def check_dependencies():
    print("\n============ DEPENDENCY CHECK ============")
    ok = sys.version_info >= MIN_PYTHON
    print(f"[{'+' if ok else '-'}] Python {sys.version.split()[0]} "
          f"(needs {MIN_PYTHON[0]}.{MIN_PYTHON[1]} or newer)")

    missing = []
    for package in PYTHON_PACKAGES:
        if importlib.util.find_spec(package) is not None:
            print(f"[+] {package}")
        else:
            print(f"[-] {package}  (missing)")
            missing.append(package)
    print("==========================================")
    logging.info("Dependency check: missing=%s", missing)

    if missing:
        answer = input(f"Install missing packages with pip? {missing} (y/n): ").strip().lower()
        if answer == "y":
            subprocess.run([sys.executable, "-m", "pip", "install"] + missing)
            logging.info("pip install run for %s", missing)


# ------------------------------------------------------ logs & report
def save_report():
    results = [check_tool(name) for name in TOOLS]
    report = {"generated": datetime.now().isoformat(timespec="seconds"),
              "system": sys.platform, "tools": results}
    with open(REPORT_FILE, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    print(f"\nReport saved to {REPORT_FILE}")
    logging.info("Report saved")


def view_logs(lines=20):
    if not os.path.exists(LOG_FILE):
        print("No log file yet.")
        return
    with open(LOG_FILE, encoding="utf-8") as f:
        content = f.readlines()
    print(f"\n----- Last {lines} log entries -----")
    print("".join(content[-lines:]))


# --------------------------------------------------------------- menu
MENU = {
    "1": ("Check installed tools and versions", scan_tools),
    "2": ("Install a missing tool", install_tool),
    "3": ("Check for updates", check_updates),
    "4": ("Check Python dependencies", check_dependencies),
    "5": ("Save status report (JSON)", save_report),
    "6": ("View logs", view_logs),
}


def main():
    logging.info("Tool Manager started")
    while True:
        print("\n=============================")
        print("   eSim Smart Tool Manager")
        print("=============================")
        for key, (label, _) in MENU.items():
            print(f"{key}. {label}")
        print("0. Exit")
        choice = input("\nEnter your choice: ").strip()
        if choice == "0":
            print("Goodbye!")
            logging.info("Tool Manager closed")
            break
        if choice in MENU:
            MENU[choice][1]()
        else:
            print("Invalid choice. Try again.")


if __name__ == "__main__":
    main()