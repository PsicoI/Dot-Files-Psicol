#!/usr/bin/env python3
"""
Hardware_scan.py
Collects and displays system and hardware information relevant to a new
system administrator. Uses only the standard library + subprocess calls
to common system utilities so it runs on a fresh OS with no extra packages.

Usage:
    python3 Hardware_scan.py           # standard scan
    python3 Hardware_scan.py -v        # verbose: includes full shell enumeration
    python3 Hardware_scan.py --verbose
"""

import argparse
import os
import platform
import shutil
import socket
import subprocess
import sys


DIVIDER = "-" * 60


def section(title):
    print(f"\n{DIVIDER}")
    print(f"  {title}")
    print(DIVIDER)


def run(cmd, timeout=10):
    """Run a shell command and return stdout, or None on failure."""
    try:
        result = subprocess.run(
            cmd,
            shell=True,
            text=True,
            capture_output=True,
            timeout=timeout,
        )
        return result.stdout.strip() if result.returncode == 0 else None
    except Exception:
        return None


def which(binary):
    """Return the full path of a binary if it exists on PATH, else None."""
    return shutil.which(binary)


# ---------------------------------------------------------------------------
# Environment detection helpers
# ---------------------------------------------------------------------------

def is_wsl():
    """Return True if running inside Windows Subsystem for Linux."""
    # Method 1: kernel release string contains 'microsoft' or 'WSL'
    release = platform.release().lower()
    if "microsoft" in release or "wsl" in release:
        return True
    # Method 2: /proc/version exists and mentions Microsoft
    try:
        with open("/proc/version") as f:
            if "microsoft" in f.read().lower():
                return True
    except OSError:
        pass
    # Method 3: WSL_DISTRO_NAME env var is set
    if os.environ.get("WSL_DISTRO_NAME"):
        return True
    return False


def wsl_info():
    """Return a dict of WSL-specific details, or None if not WSL."""
    if not is_wsl():
        return None
    info = {}
    info["distro"]         = os.environ.get("WSL_DISTRO_NAME", "unknown")
    info["wsl_version"]    = run("wsl.exe --version 2>/dev/null | head -1") or "WSL 1 (or wsl.exe unavailable)"
    info["windows_host"]   = run("cmd.exe /c ver 2>/dev/null") or run("powershell.exe -Command '[System.Environment]::OSVersion.VersionString' 2>/dev/null") or "unavailable"
    info["windows_user"]   = os.environ.get("WINDOWS_USERNAME") or run("cmd.exe /c echo %USERNAME% 2>/dev/null") or "unavailable"
    info["win_home"]       = os.environ.get("USERPROFILE") or run("cmd.exe /c echo %USERPROFILE% 2>/dev/null") or "unavailable"
    return info


# ---------------------------------------------------------------------------
# Shell enumeration
# ---------------------------------------------------------------------------

# Candidates to probe — (binary_name, display_name, version_flag)
SHELL_CANDIDATES = [
    ("bash",        "Bash",             "--version"),
    ("zsh",         "Zsh",              "--version"),
    ("fish",        "Fish",             "--version"),
    ("ksh",         "KornShell (ksh)",  "--version"),
    ("tcsh",        "tcsh",             "--version"),
    ("csh",         "csh",              "--version"),
    ("dash",        "Dash",             "--version"),
    ("sh",          "sh",               "--version"),
    ("elvish",      "Elvish",           "--version"),
    ("nushell",     "Nushell",          "--version"),
    ("xonsh",       "xonsh",            "--version"),
    # PowerShell variants — checked separately below
]

POWERSHELL_CANDIDATES = [
    ("pwsh",        "PowerShell Core (pwsh)"),
    ("powershell",  "Windows PowerShell"),
    ("powershell.exe", "Windows PowerShell (via .exe)"),
    ("pwsh.exe",    "PowerShell Core (pwsh.exe)"),
]


def get_shell_version(binary, flag):
    """Try to get a one-line version string from a shell binary."""
    path = which(binary)
    if not path:
        return None, None
    version = run(f'"{path}" {flag} 2>&1 | head -1')
    return path, version or "(version unavailable)"


def enumerate_shells(verbose):
    """Print information about available shells on the system."""
    section("Available Shells")

    # --- Current shell ---
    current = os.environ.get("SHELL", "unknown")
    print(f"  Current shell   : {current}")

    # --- /etc/shells (the authoritative list on POSIX systems) ---
    etc_shells = []
    try:
        with open("/etc/shells") as f:
            etc_shells = [l.strip() for l in f if l.strip() and not l.startswith("#")]
        print(f"\n  /etc/shells entries ({len(etc_shells)}):")
        for s in etc_shells:
            print(f"    {s}")
    except OSError:
        print("  /etc/shells      : not found (non-POSIX or WSL minimal install)")

    if not verbose:
        return

    # --- Probe each candidate ---
    print(f"\n  Probing known shells on PATH:")
    found = []
    for binary, display, flag in SHELL_CANDIDATES:
        path, version = get_shell_version(binary, flag)
        if path:
            found.append((display, path, version))
            status = f"FOUND   {path}"
            print(f"    [{status}]")
            print(f"      Version : {version}")
        else:
            print(f"    [NOT FOUND] {display} ({binary})")

    # --- PowerShell ---
    print(f"\n  Probing PowerShell variants:")
    ps_found = []
    for binary, display in POWERSHELL_CANDIDATES:
        path = which(binary)
        if path:
            version = run(f'"{path}" -NoProfile -Command "$PSVersionTable.PSVersion.ToString()" 2>/dev/null') \
                   or run(f'"{path}" --version 2>/dev/null') \
                   or "(version unavailable)"
            ps_found.append((display, path, version))
            print(f"    [FOUND  ] {display}")
            print(f"      Path    : {path}")
            print(f"      Version : {version}")
        else:
            print(f"    [NOT FOUND] {display}")

    # --- WSL-specific shell bridge ---
    if is_wsl():
        print(f"\n  WSL shell bridge:")
        for win_shell in ("cmd.exe", "powershell.exe", "pwsh.exe"):
            path = which(win_shell)
            if path:
                print(f"    [FOUND  ] {win_shell} → {path}")
            else:
                # also try common Windows paths accessible from WSL
                win_path = f"/mnt/c/Windows/System32/{win_shell}"
                if os.path.isfile(win_path):
                    print(f"    [FOUND  ] {win_shell} → {win_path} (via /mnt/c)")
                else:
                    print(f"    [NOT FOUND] {win_shell}")

    # --- Summary ---
    total = len(found) + len(ps_found)
    print(f"\n  Total shells found : {total}")


# ---------------------------------------------------------------------------
# Standard scan sections
# ---------------------------------------------------------------------------

def os_info(verbose):
    section("Operating System")
    system = platform.system()
    print(f"  System      : {system}")
    print(f"  Node        : {platform.node()}")
    print(f"  Release     : {platform.release()}")
    print(f"  Version     : {platform.version()}")
    print(f"  Machine     : {platform.machine()}")
    print(f"  Processor   : {platform.processor() or 'see CPU section'}")

    if system == "Linux":
        distro = run("grep PRETTY_NAME /etc/os-release | cut -d= -f2 | tr -d '\"'")
        print(f"  Distro      : {distro or 'unavailable'}")

    # WSL detection — always shown, not just verbose
    wsl = wsl_info()
    if wsl:
        print(f"\n  WSL Detected:")
        print(f"    Distro        : {wsl['distro']}")
        print(f"    WSL Version   : {wsl['wsl_version']}")
        print(f"    Windows Host  : {wsl['windows_host']}")
        print(f"    Windows User  : {wsl['windows_user']}")
        print(f"    Windows Home  : {wsl['win_home']}")
    elif system == "Linux":
        print(f"  WSL           : No")


def cpu_info():
    section("CPU")
    system = platform.system()

    if system == "Linux":
        model   = run("grep 'model name' /proc/cpuinfo | head -1 | cut -d: -f2")
        cores_p = run("grep -c '^processor' /proc/cpuinfo")
        cores_l = run("nproc")
        freq    = run("grep 'cpu MHz' /proc/cpuinfo | head -1 | cut -d: -f2")
        print(f"  Model          : {(model or '').strip()}")
        print(f"  Physical cores : {cores_p or 'unavailable'}")
        print(f"  Logical cores  : {cores_l or 'unavailable'}")
        print(f"  Current MHz    : {(freq or '').strip() or 'unavailable'}")

    elif system == "Darwin":
        model  = run("sysctl -n machdep.cpu.brand_string")
        cores  = run("sysctl -n hw.physicalcpu")
        lcores = run("sysctl -n hw.logicalcpu")
        print(f"  Model          : {model or 'unavailable'}")
        print(f"  Physical cores : {cores or 'unavailable'}")
        print(f"  Logical cores  : {lcores or 'unavailable'}")

    else:
        print("  CPU detail not implemented for this OS")


def memory_info():
    section("Memory")
    system = platform.system()

    if system == "Linux":
        raw = run("cat /proc/meminfo") or ""
        mem = {}
        for line in raw.splitlines():
            if ":" in line:
                key, val = line.split(":", 1)
                mem[key.strip()] = val.strip()

        def kb_to_gb(kb_str):
            try:
                return f"{int(kb_str.split()[0]) / 1024 / 1024:.2f} GB"
            except Exception:
                return kb_str

        print(f"  Total RAM   : {kb_to_gb(mem.get('MemTotal', 'N/A'))}")
        print(f"  Available   : {kb_to_gb(mem.get('MemAvailable', 'N/A'))}")
        print(f"  Used        : ", end="")
        try:
            total = int(mem['MemTotal'].split()[0])
            avail = int(mem['MemAvailable'].split()[0])
            used  = total - avail
            print(f"{used / 1024 / 1024:.2f} GB  ({used * 100 // total}%)")
        except Exception:
            print("N/A")
        print(f"  Swap Total  : {kb_to_gb(mem.get('SwapTotal', 'N/A'))}")

    elif system == "Darwin":
        total  = run("sysctl -n hw.memsize")
        vmstat = run("vm_stat")
        try:
            gb = int(total) / 1024 / 1024 / 1024
            print(f"  Total RAM   : {gb:.2f} GB")
        except Exception:
            print(f"  Total RAM   : {total or 'unavailable'}")
        if vmstat:
            print(f"  vm_stat:\n{vmstat}")

    else:
        print("  Memory detail not implemented for this OS")


def disk_info():
    section("Disk Usage")
    output = run("df -h --output=source,size,used,avail,pcent,target 2>/dev/null || df -h") or ""
    lines = [l for l in output.splitlines()
             if not any(skip in l for skip in ("tmpfs", "devtmpfs", "udev", "overlay"))]
    for line in lines:
        print(f"  {line}")


def network_info():
    section("Network")
    print(f"  Hostname    : {socket.gethostname()}")
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            print(f"  Primary IP  : {s.getsockname()[0]}")
    except Exception:
        print("  Primary IP  : [unavailable]")

    iface_out = run("ip -brief address show 2>/dev/null || ifconfig")
    if iface_out:
        print(f"\n  Interfaces:\n{iface_out}")


def uptime_info():
    section("Uptime & Load")
    print(f"  {run('uptime') or 'unavailable'}")


def env_info(verbose):
    section("Shell & Environment")
    print(f"  User        : {os.environ.get('USER', os.environ.get('LOGNAME', 'unknown'))}")
    print(f"  Shell       : {os.environ.get('SHELL', 'unknown')}")
    print(f"  Home        : {os.path.expanduser('~')}")
    print(f"  Python      : {sys.version.split()[0]}  ({sys.executable})")

    if verbose:
        print(f"  PATH entries:")
        for p in os.environ.get("PATH", "").split(":"):
            print(f"    {p}")
    else:
        print(f"  PATH        : {os.environ.get('PATH', 'unknown')}")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def parse_args():
    parser = argparse.ArgumentParser(
        description="Scan and report system and hardware information.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="  -v / --verbose adds full shell enumeration and expanded PATH output.",
    )
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Enable verbose output: enumerate all available shells, WSL bridge, expanded env",
    )
    return parser.parse_args()


def main():
    args = parse_args()
    verbose = args.verbose

    print("=" * 60)
    print("  SYSTEM & HARDWARE SCAN" + ("  [VERBOSE]" if verbose else ""))
    print("=" * 60)

    os_info(verbose)
    cpu_info()
    memory_info()
    disk_info()
    network_info()
    uptime_info()
    env_info(verbose)
    enumerate_shells(verbose)

    print(f"\n{'=' * 60}")
    print("  Scan complete.")
    print("=" * 60)
    return 0


if __name__ == "__main__":
    sys.exit(main())
