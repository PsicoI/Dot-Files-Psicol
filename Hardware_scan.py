#!/usr/bin/env python3
"""
Hardware_scan.py
Collects and displays system and hardware information relevant to a new
system administrator. Uses only the standard library + subprocess calls
to common system utilities so it runs on a fresh OS with no extra packages.

Usage:
    python3 Hardware_scan.py           # standard scan
    python3 Hardware_scan.py -v        # verbose: full shell enumeration + expanded env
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
    release = platform.release().lower()
    if "microsoft" in release or "wsl" in release:
        return True
    try:
        with open("/proc/version") as f:
            if "microsoft" in f.read().lower():
                return True
    except OSError:
        pass
    if os.environ.get("WSL_DISTRO_NAME"):
        return True
    return False


def wsl_info():
    """Return a dict of WSL-specific details, or None if not WSL."""
    if not is_wsl():
        return None
    return {
        "distro":       os.environ.get("WSL_DISTRO_NAME", "unknown"),
        "wsl_version":  run("wsl.exe --version 2>/dev/null | head -1") or "WSL 1 (or wsl.exe unavailable)",
        "windows_host": run("cmd.exe /c ver 2>/dev/null")
                        or run("powershell.exe -Command '[System.Environment]::OSVersion.VersionString' 2>/dev/null")
                        or "unavailable",
        "windows_user": os.environ.get("WINDOWS_USERNAME")
                        or run("cmd.exe /c echo %USERNAME% 2>/dev/null")
                        or "unavailable",
        "win_home":     os.environ.get("USERPROFILE")
                        or run("cmd.exe /c echo %USERPROFILE% 2>/dev/null")
                        or "unavailable",
    }


# ---------------------------------------------------------------------------
# Shell enumeration
# ---------------------------------------------------------------------------

SHELL_CANDIDATES = [
    ("bash",    "Bash",              "--version"),
    ("zsh",     "Zsh",               "--version"),
    ("fish",    "Fish",              "--version"),
    ("ksh",     "KornShell (ksh)",   "--version"),
    ("tcsh",    "tcsh",              "--version"),
    ("csh",     "csh",               "--version"),
    ("dash",    "Dash",              "--version"),
    ("sh",      "sh",                "--version"),
    ("elvish",  "Elvish",            "--version"),
    ("nushell", "Nushell",           "--version"),
    ("xonsh",   "xonsh",             "--version"),
]

POWERSHELL_CANDIDATES = [
    ("pwsh",           "PowerShell Core (pwsh)"),
    ("powershell",     "Windows PowerShell"),
    ("powershell.exe", "Windows PowerShell (via .exe)"),
    ("pwsh.exe",       "PowerShell Core (pwsh.exe)"),
]


def get_shell_version(binary, flag):
    path = which(binary)
    if not path:
        return None, None
    version = run(f'"{path}" {flag} 2>&1 | head -1')
    return path, version or "(version unavailable)"


def enumerate_shells(verbose, findings):
    section("Available Shells")

    current = os.environ.get("SHELL", "unknown")
    print(f"  Current shell   : {current}")
    findings["current_shell"] = current

    etc_shells = []
    try:
        with open("/etc/shells") as f:
            etc_shells = [l.strip() for l in f if l.strip() and not l.startswith("#")]
        print(f"\n  /etc/shells entries ({len(etc_shells)}):")
        for s in etc_shells:
            print(f"    {s}")
    except OSError:
        print("  /etc/shells      : not found (non-POSIX or WSL minimal install)")

    findings["etc_shells"] = etc_shells

    if not verbose:
        return

    # --- Probe POSIX shells ---
    print(f"\n  Probing known shells on PATH:")
    found_shells = []
    for binary, display, flag in SHELL_CANDIDATES:
        path, version = get_shell_version(binary, flag)
        if path:
            found_shells.append({"name": display, "path": path, "version": version})
            print(f"    [FOUND  ] {display}")
            print(f"      Path    : {path}")
            print(f"      Version : {version}")
        else:
            print(f"    [NOT FOUND] {display} ({binary})")

    # --- Probe PowerShell variants ---
    print(f"\n  Probing PowerShell variants:")
    found_ps = []
    for binary, display in POWERSHELL_CANDIDATES:
        path = which(binary)
        if path:
            version = (
                run(f'"{path}" -NoProfile -Command "$PSVersionTable.PSVersion.ToString()" 2>/dev/null')
                or run(f'"{path}" --version 2>/dev/null')
                or "(version unavailable)"
            )
            found_ps.append({"name": display, "path": path, "version": version})
            print(f"    [FOUND  ] {display}")
            print(f"      Path    : {path}")
            print(f"      Version : {version}")
        else:
            print(f"    [NOT FOUND] {display}")

    # --- WSL shell bridge ---
    found_bridge = []
    if is_wsl():
        print(f"\n  WSL shell bridge:")
        for win_shell in ("cmd.exe", "powershell.exe", "pwsh.exe"):
            path = which(win_shell)
            if not path:
                win_path = f"/mnt/c/Windows/System32/{win_shell}"
                path = win_path if os.path.isfile(win_path) else None
            if path:
                found_bridge.append({"name": win_shell, "path": path})
                print(f"    [FOUND  ] {win_shell} → {path}")
            else:
                print(f"    [NOT FOUND] {win_shell}")

    findings["found_shells"]    = found_shells
    findings["found_ps"]        = found_ps
    findings["found_bridge"]    = found_bridge

    total = len(found_shells) + len(found_ps)
    findings["total_shells_found"] = total
    print(f"\n  Total shells found : {total}")


# ---------------------------------------------------------------------------
# Standard scan sections
# ---------------------------------------------------------------------------

def os_info(verbose, findings):
    section("Operating System")
    system = platform.system()
    print(f"  System      : {system}")
    print(f"  Node        : {platform.node()}")
    print(f"  Release     : {platform.release()}")
    print(f"  Version     : {platform.version()}")
    print(f"  Machine     : {platform.machine()}")
    print(f"  Processor   : {platform.processor() or 'see CPU section'}")

    distro = None
    if system == "Linux":
        distro = run("grep PRETTY_NAME /etc/os-release | cut -d= -f2 | tr -d '\"'")
        print(f"  Distro      : {distro or 'unavailable'}")

    findings["os_system"]  = system
    findings["os_node"]    = platform.node()
    findings["os_release"] = platform.release()
    findings["os_machine"] = platform.machine()
    findings["os_distro"]  = distro or system

    wsl = wsl_info()
    if wsl:
        print(f"\n  WSL Detected:")
        print(f"    Distro        : {wsl['distro']}")
        print(f"    WSL Version   : {wsl['wsl_version']}")
        print(f"    Windows Host  : {wsl['windows_host']}")
        print(f"    Windows User  : {wsl['windows_user']}")
        print(f"    Windows Home  : {wsl['win_home']}")
        findings["wsl"] = wsl
    else:
        findings["wsl"] = None
        if system == "Linux":
            print(f"  WSL           : No")


def cpu_info(findings):
    section("CPU")
    system = platform.system()

    model = cores_p = cores_l = None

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
        model   = run("sysctl -n machdep.cpu.brand_string")
        cores_p = run("sysctl -n hw.physicalcpu")
        cores_l = run("sysctl -n hw.logicalcpu")
        print(f"  Model          : {model or 'unavailable'}")
        print(f"  Physical cores : {cores_p or 'unavailable'}")
        print(f"  Logical cores  : {cores_l or 'unavailable'}")

    else:
        print("  CPU detail not implemented for this OS")

    findings["cpu_model"]   = (model or "").strip() or "unavailable"
    findings["cpu_cores_p"] = cores_p or "unavailable"
    findings["cpu_cores_l"] = cores_l or "unavailable"


def memory_info(findings):
    section("Memory")
    system = platform.system()

    total_gb = used_pct = swap_gb = None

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
            used_pct = used * 100 // total
            total_gb = f"{total / 1024 / 1024:.2f} GB"
            print(f"{used / 1024 / 1024:.2f} GB  ({used_pct}%)")
        except Exception:
            print("N/A")
        swap_gb = kb_to_gb(mem.get('SwapTotal', 'N/A'))
        print(f"  Swap Total  : {swap_gb}")

    elif system == "Darwin":
        total  = run("sysctl -n hw.memsize")
        vmstat = run("vm_stat")
        try:
            gb = int(total) / 1024 / 1024 / 1024
            total_gb = f"{gb:.2f} GB"
            print(f"  Total RAM   : {total_gb}")
        except Exception:
            print(f"  Total RAM   : {total or 'unavailable'}")
        if vmstat:
            print(f"  vm_stat:\n{vmstat}")

    else:
        print("  Memory detail not implemented for this OS")

    findings["mem_total"]    = total_gb or "unavailable"
    findings["mem_used_pct"] = f"{used_pct}%" if used_pct is not None else "unavailable"
    findings["mem_swap"]     = swap_gb or "unavailable"


def disk_info(findings):
    section("Disk Usage")
    output = run("df -h --output=source,size,used,avail,pcent,target 2>/dev/null || df -h") or ""
    lines = [l for l in output.splitlines()
             if not any(skip in l for skip in ("tmpfs", "devtmpfs", "udev", "overlay"))]
    for line in lines:
        print(f"  {line}")

    # Collect real mount points for summary (skip the header line)
    mounts = []
    for line in lines[1:]:
        parts = line.split()
        if len(parts) >= 5:
            mounts.append({"device": parts[0], "size": parts[1], "used": parts[2],
                           "avail": parts[3], "pct": parts[4],
                           "mount": parts[5] if len(parts) > 5 else "?"})
    findings["disks"] = mounts


def network_info(findings):
    section("Network")
    hostname   = socket.gethostname()
    primary_ip = "unavailable"

    print(f"  Hostname    : {hostname}")
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            primary_ip = s.getsockname()[0]
            print(f"  Primary IP  : {primary_ip}")
    except Exception:
        print("  Primary IP  : [unavailable]")

    iface_out = run("ip -brief address show 2>/dev/null || ifconfig")
    if iface_out:
        print(f"\n  Interfaces:\n{iface_out}")

    # Collect interface names for summary
    ifaces = []
    if iface_out:
        for line in iface_out.splitlines():
            parts = line.split()
            if parts:
                ifaces.append(parts[0])

    findings["hostname"]   = hostname
    findings["primary_ip"] = primary_ip
    findings["ifaces"]     = ifaces


def uptime_info(findings):
    section("Uptime & Load")
    uptime = run('uptime') or "unavailable"
    print(f"  {uptime}")
    findings["uptime"] = uptime


def env_info(verbose, findings):
    section("Shell & Environment")
    user   = os.environ.get("USER", os.environ.get("LOGNAME", "unknown"))
    shell  = os.environ.get("SHELL", "unknown")
    home   = os.path.expanduser("~")
    python = f"{sys.version.split()[0]}  ({sys.executable})"

    print(f"  User        : {user}")
    print(f"  Shell       : {shell}")
    print(f"  Home        : {home}")
    print(f"  Python      : {python}")

    if verbose:
        print(f"  PATH entries:")
        for p in os.environ.get("PATH", "").split(":"):
            print(f"    {p}")
    else:
        print(f"  PATH        : {os.environ.get('PATH', 'unknown')}")

    findings["env_user"]   = user
    findings["env_shell"]  = shell
    findings["env_home"]   = home
    findings["env_python"] = python


# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------

def system_summary(findings, verbose):
    """Print a consolidated summary of all findings collected during the scan."""
    print(f"\n{'=' * 60}")
    print("  SYSTEM SUMMARY")
    print(f"{'=' * 60}")

    # --- Operating System ---
    print(f"\n  [Operating System]")
    print(f"    OS          : {findings.get('os_distro') or findings.get('os_system', 'unknown')}")
    print(f"    Kernel      : {findings.get('os_release', 'unknown')}")
    print(f"    Hostname    : {findings.get('os_node', 'unknown')}")
    print(f"    Architecture: {findings.get('os_machine', 'unknown')}")
    wsl = findings.get("wsl")
    if wsl:
        print(f"    WSL         : YES — {wsl['distro']} on {wsl['windows_host']}")
    else:
        print(f"    WSL         : No")

    # --- Hardware ---
    print(f"\n  [Hardware]")
    print(f"    CPU         : {findings.get('cpu_model', 'unknown')}")
    print(f"    Cores       : {findings.get('cpu_cores_p', '?')} physical / {findings.get('cpu_cores_l', '?')} logical")
    print(f"    RAM         : {findings.get('mem_total', 'unknown')}  (used: {findings.get('mem_used_pct', '?')})")
    print(f"    Swap        : {findings.get('mem_swap', 'unknown')}")

    # --- Disks ---
    print(f"\n  [Disks]")
    disks = findings.get("disks", [])
    if disks:
        for d in disks:
            print(f"    {d['mount']:<20} {d['size']:>6} total  {d['used']:>6} used  ({d['pct']})  [{d['device']}]")
    else:
        print("    No real filesystems detected")

    # --- Network ---
    print(f"\n  [Network]")
    print(f"    Hostname    : {findings.get('hostname', 'unknown')}")
    print(f"    Primary IP  : {findings.get('primary_ip', 'unknown')}")
    ifaces = findings.get("ifaces", [])
    if ifaces:
        print(f"    Interfaces  : {', '.join(ifaces)}")

    # --- Uptime ---
    print(f"\n  [System State]")
    print(f"    Uptime      : {findings.get('uptime', 'unknown')}")

    # --- Environment ---
    print(f"\n  [Environment]")
    print(f"    User        : {findings.get('env_user', 'unknown')}")
    print(f"    Home        : {findings.get('env_home', 'unknown')}")
    print(f"    Python      : {findings.get('env_python', 'unknown')}")
    print(f"    Login Shell : {findings.get('env_shell', 'unknown')}")

    # --- Shells (always shown in summary, detail level varies) ---
    print(f"\n  [Available Shells]")
    print(f"    Current     : {findings.get('current_shell', 'unknown')}")

    etc_shells = findings.get("etc_shells", [])
    if etc_shells:
        print(f"    /etc/shells : {', '.join(etc_shells)}")

    if verbose:
        found_shells = findings.get("found_shells", [])
        found_ps     = findings.get("found_ps", [])
        found_bridge = findings.get("found_bridge", [])

        if found_shells:
            print(f"\n    POSIX shells found ({len(found_shells)}):")
            for s in found_shells:
                print(f"      {s['name']:<25} {s['path']}")
                print(f"        {s['version']}")

        if found_ps:
            print(f"\n    PowerShell variants found ({len(found_ps)}):")
            for s in found_ps:
                print(f"      {s['name']:<35} {s['path']}")
                print(f"        Version: {s['version']}")

        if found_bridge:
            print(f"\n    WSL shell bridge ({len(found_bridge)}):")
            for s in found_bridge:
                print(f"      {s['name']:<20} {s['path']}")

        total = findings.get("total_shells_found", 0)
        print(f"\n    Total shells found on PATH : {total}")

    print(f"\n{'=' * 60}")
    print("  Scan complete.")
    print("=" * 60)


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
    args    = parse_args()
    verbose = args.verbose

    findings  = {}
    exit_code = 0

    print("=" * 60)
    print("  SYSTEM & HARDWARE SCAN" + ("  [VERBOSE]" if verbose else ""))
    print("=" * 60)

    sections = [
        lambda: os_info(verbose, findings),
        lambda: cpu_info(findings),
        lambda: memory_info(findings),
        lambda: disk_info(findings),
        lambda: network_info(findings),
        lambda: uptime_info(findings),
        lambda: env_info(verbose, findings),
        lambda: enumerate_shells(verbose, findings),
    ]

    for section_fn in sections:
        try:
            section_fn()
        except Exception as exc:
            print(f"  ERROR in scan section: {exc}", file=sys.stderr)
            exit_code = 1

    system_summary(findings, verbose)

    return exit_code


if __name__ == "__main__":
    sys.exit(main())
