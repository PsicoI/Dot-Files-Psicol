#!/usr/bin/env bash
# test_DotSetup.sh — validates DotSetup.sh components without running the full
# installer. Each test is isolated; failures are collected and reported at the end.

set -o pipefail
set -o nounset

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PASS=0
FAIL=0
FAILURES=()

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
pass() { echo "  [PASS] $1"; PASS=$((PASS+1)); }
fail() { echo "  [FAIL] $1"; FAIL=$((FAIL+1)); FAILURES+=("$1"); }

assert_eq() {
    local desc="$1" expected="$2" actual="$3"
    [[ "$actual" == "$expected" ]] && pass "$desc" || fail "$desc (expected='$expected' got='$actual')"
}

assert_contains() {
    local desc="$1" needle="$2" haystack="$3"
    [[ "$haystack" == *"$needle"* ]] && pass "$desc" || fail "$desc (needle='$needle' not in output)"
}

assert_file_exists()  { [[ -e "$2" ]] && pass "$1" || fail "$1 ($2 not found)"; }
assert_symlink()      { [[ -L "$2" ]] && pass "$1" || fail "$1 ($2 is not a symlink)"; }
assert_zero()         { [[ "$2" -eq 0 ]] && pass "$1" || fail "$1 (exit code $2)"; }
assert_nonzero()      { [[ "$2" -ne 0 ]] && pass "$1" || fail "$1 (expected non-zero, got $2)"; }


# ---------------------------------------------------------------------------
# Task 1 — local bin / PATH setup
# ---------------------------------------------------------------------------
section_1() {
    echo ""
    echo "=== Task 1: Local Bin Setup ==="

    # T1-1: hello_local_bin script exists in dotfiles/bin
    assert_file_exists "T1-1: hello_local_bin exists in bin/" \
        "${SCRIPT_DIR}/bin/hello_local_bin"

    # T1-2: hello_local_bin is executable
    [[ -x "${SCRIPT_DIR}/bin/hello_local_bin" ]] \
        && pass "T1-2: hello_local_bin is executable" \
        || fail "T1-2: hello_local_bin is not executable"

    # T1-3: hello_local_bin produces expected output when run directly
    local hb_out
    hb_out=$("${SCRIPT_DIR}/bin/hello_local_bin" 2>&1)
    assert_contains "T1-3: hello_local_bin prints 'Hello from local bin folder'" \
        "Hello from local bin folder" "$hb_out"

    # T1-4: $HOME/bin symlink exists and points to dotfiles/bin
    assert_symlink "T1-4: \$HOME/bin is a symlink" "$HOME/bin"

    local link_target
    link_target="$(readlink -f "$HOME/bin" 2>/dev/null || true)"
    assert_eq "T1-5: \$HOME/bin points to dotfiles/bin" \
        "${SCRIPT_DIR}/bin" "$link_target"

    # T1-6: .bashrc contains PATH entry for $HOME/bin
    if [[ -f "$HOME/.bashrc" ]]; then
        grep -q 'HOME/bin' "$HOME/.bashrc" \
            && pass "T1-6: \$HOME/bin PATH entry present in .bashrc" \
            || fail "T1-6: \$HOME/bin PATH entry missing from .bashrc"
    else
        fail "T1-6: .bashrc not found"
    fi

    # T1-7: hello_local_bin is reachable on PATH (requires $HOME/bin already in PATH)
    local sourced_path="${HOME}/bin:${PATH}"
    if PATH="$sourced_path" command -v hello_local_bin &>/dev/null; then
        pass "T1-7: hello_local_bin is reachable on PATH"
    else
        fail "T1-7: hello_local_bin not reachable on PATH (may need to source .bashrc)"
    fi
}


# ---------------------------------------------------------------------------
# Task 2 — Conda environment
# ---------------------------------------------------------------------------
section_2() {
    echo ""
    echo "=== Task 2: Conda / Python Environment ==="

    # T2-1: miniconda.sh installer was removed after setup
    [[ ! -f "$HOME/miniconda.sh" ]] \
        && pass "T2-1: miniconda.sh installer removed" \
        || fail "T2-1: miniconda.sh still present in \$HOME"

    # T2-2: miniconda directory exists
    assert_file_exists "T2-2: \$HOME/miniconda directory exists" "$HOME/miniconda"

    # T2-3: conda binary is present
    assert_file_exists "T2-3: conda binary exists" "$HOME/miniconda/bin/conda"

    # T2-4: conda runs without error
    local conda_rc=0
    "$HOME/miniconda/bin/conda" --version &>/dev/null || conda_rc=$?
    assert_zero "T2-4: conda --version exits 0" $conda_rc

    # T2-5: test_env environment exists
    local envs
    envs=$("$HOME/miniconda/bin/conda" env list 2>/dev/null || true)
    assert_contains "T2-5: test_env environment exists" "test_env" "$envs"

    # T2-6: requirements.txt is present
    assert_file_exists "T2-6: requirements.txt exists" "${SCRIPT_DIR}/requirements.txt"

    # T2-7: packages from requirements.txt are installed in test_env
    local py_bin="$HOME/miniconda/envs/test_env/bin/python"
    if [[ -x "$py_bin" ]]; then
        while IFS= read -r pkg || [[ -n "$pkg" ]]; do
            [[ -z "$pkg" || "$pkg" == \#* ]] && continue
            local import_name="$pkg"
            # map pip names to importable names
            case "$pkg" in
                bs4)     import_name="bs4"     ;;
                lxml)    import_name="lxml"    ;;
                pandas)  import_name="pandas"  ;;
                requests)import_name="requests";;
            esac
            "$py_bin" -c "import ${import_name}" &>/dev/null \
                && pass "T2-7: '$import_name' importable in test_env" \
                || fail "T2-7: '$import_name' NOT importable in test_env"
        done < "${SCRIPT_DIR}/requirements.txt"
    else
        fail "T2-7: test_env python binary not found at $py_bin"
    fi

    # T2-8: task2.py runs successfully inside test_env
    if [[ -x "$py_bin" ]]; then
        local task2_out task2_rc=0
        task2_out=$("$py_bin" "${SCRIPT_DIR}/task2.py" 2>&1) || task2_rc=$?
        assert_zero "T2-8: task2.py exits 0" $task2_rc
        assert_contains "T2-8: task2.py prints success message" \
            "Successfully loaded new Python Modules" "$task2_out"
    else
        fail "T2-8: skipped — test_env python not found"
    fi
}


# ---------------------------------------------------------------------------
# Task 3 — apt package installation
# ---------------------------------------------------------------------------
section_3() {
    echo ""
    echo "=== Task 3: Package Installation ==="

    # T3-1: packages.txt exists
    assert_file_exists "T3-1: packages.txt exists" "${SCRIPT_DIR}/packages.txt"

    # T3-2: packages.txt is non-empty (ignoring comments/blanks)
    local pkg_count
    pkg_count=$(grep -c -v '^\s*#\|^\s*$' "${SCRIPT_DIR}/packages.txt" 2>/dev/null || echo 0)
    [[ "$pkg_count" -gt 0 ]] \
        && pass "T3-2: packages.txt contains $pkg_count package entries" \
        || fail "T3-2: packages.txt is empty"

    # T3-3: dpkg verify each package listed in packages.txt
    local pkg_failed=0
    while IFS= read -r pkg || [[ -n "$pkg" ]]; do
        [[ -z "$pkg" || "$pkg" == \#* ]] && continue
        if dpkg -s "$pkg" &>/dev/null; then
            pass "T3-3: '$pkg' is installed (dpkg)"
        else
            fail "T3-3: '$pkg' NOT installed (dpkg)"
            pkg_failed=1
        fi
    done < <(grep -v '^\s*#\|^\s*$' "${SCRIPT_DIR}/packages.txt")

    [[ $pkg_failed -eq 0 ]] && pass "T3-3: all packages verified" || true
}


# ---------------------------------------------------------------------------
# Task 4 — Hardware_scan.py
# ---------------------------------------------------------------------------
section_4() {
    echo ""
    echo "=== Task 4: Hardware Scan ==="

    # T4-1: Hardware_scan.py exists
    assert_file_exists "T4-1: Hardware_scan.py exists" "${SCRIPT_DIR}/Hardware_scan.py"

    # T4-2: script exits 0 (standard scan)
    local scan_out scan_rc=0
    scan_out=$(python3 "${SCRIPT_DIR}/Hardware_scan.py" 2>&1) || scan_rc=$?
    assert_zero "T4-2: Hardware_scan.py exits 0" $scan_rc

    # T4-3: OS section present
    assert_contains "T4-3: output contains OS section" "Operating System" "$scan_out"

    # T4-4: detected OS is Linux or Darwin
    local os_line
    os_line=$(echo "$scan_out" | grep -i "System\s*:" | head -1 || true)
    [[ "$os_line" == *"Linux"* || "$os_line" == *"Darwin"* ]] \
        && pass "T4-4: OS correctly detected (Linux/Darwin)" \
        || fail "T4-4: OS detection unexpected: '$os_line'"

    # T4-5: CPU section present
    assert_contains "T4-5: output contains CPU section" "CPU" "$scan_out"

    # T4-6: Memory section present
    assert_contains "T4-6: output contains Memory section" "Memory" "$scan_out"

    # T4-7: Network section present
    assert_contains "T4-7: output contains Network section" "Network" "$scan_out"

    # T4-8: System Summary present
    assert_contains "T4-8: output contains SYSTEM SUMMARY" "SYSTEM SUMMARY" "$scan_out"

    # T4-9: Scan complete marker present
    assert_contains "T4-9: output ends with 'Scan complete'" "Scan complete" "$scan_out"

    # T4-10: verbose flag exits 0
    local verb_rc=0
    python3 "${SCRIPT_DIR}/Hardware_scan.py" --verbose &>/dev/null || verb_rc=$?
    assert_zero "T4-10: Hardware_scan.py --verbose exits 0" $verb_rc

    # T4-11: DotSetup.sh calls Hardware_scan.py and checks its return code
    grep -q 'Hardware_scan.py' "${SCRIPT_DIR}/DotSetup.sh" \
        && pass "T4-11: DotSetup.sh invokes Hardware_scan.py" \
        || fail "T4-11: DotSetup.sh does not invoke Hardware_scan.py"

    grep -q '\$?' "${SCRIPT_DIR}/DotSetup.sh" \
        && pass "T4-11: DotSetup.sh checks Hardware_scan.py return code" \
        || fail "T4-11: DotSetup.sh does not check Hardware_scan.py return code"
}


# ---------------------------------------------------------------------------
# DotSetup.sh static checks (syntax + flag coverage)
# ---------------------------------------------------------------------------
section_static() {
    echo ""
    echo "=== DotSetup.sh Static Checks ==="

    # S-1: script exists
    assert_file_exists "S-1: DotSetup.sh exists" "${SCRIPT_DIR}/DotSetup.sh"

    # S-2: bash syntax check
    local syntax_rc=0
    bash -n "${SCRIPT_DIR}/DotSetup.sh" 2>/dev/null || syntax_rc=$?
    assert_zero "S-2: DotSetup.sh passes bash -n syntax check" $syntax_rc

    # S-3: required flags present
    for flag in "\-c" "\-\-conda" "\-v" "\-\-verbose" "\-p" "\-\-get-packages" "\-g" "\-\-github" "\-h" "\-\-help"; do
        grep -q "$flag" "${SCRIPT_DIR}/DotSetup.sh" \
            && pass "S-3: flag '$flag' present in DotSetup.sh" \
            || fail "S-3: flag '$flag' missing from DotSetup.sh"
    done

    # S-4: DOTFILES placeholder defined
    grep -q 'DOTFILES' "${SCRIPT_DIR}/DotSetup.sh" \
        && pass "S-4: DOTFILES variable defined in DotSetup.sh" \
        || fail "S-4: DOTFILES variable missing from DotSetup.sh"

    # S-5: GH_AUTH flag and gh_auth function present
    grep -q 'GH_AUTH' "${SCRIPT_DIR}/DotSetup.sh" \
        && pass "S-5: GH_AUTH flag present" \
        || fail "S-5: GH_AUTH flag missing"

    grep -q 'gh_auth' "${SCRIPT_DIR}/DotSetup.sh" \
        && pass "S-5: gh_auth function present" \
        || fail "S-5: gh_auth function missing"

    # S-6: set -o nounset / errexit / pipefail guards present
    for guard in nounset errexit pipefail; do
        grep -q "$guard" "${SCRIPT_DIR}/DotSetup.sh" \
            && pass "S-6: set -o $guard present" \
            || fail "S-6: set -o $guard missing"
    done
}


# ---------------------------------------------------------------------------
# Run all sections
# ---------------------------------------------------------------------------
echo "========================================================"
echo "  DotSetup.sh Test Suite"
echo "========================================================"

section_static
section_1
section_2
section_3
section_4

# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------
echo ""
echo "========================================================"
echo "  Results: ${PASS} passed, ${FAIL} failed"
echo "========================================================"
if [[ ${#FAILURES[@]} -gt 0 ]]; then
    echo ""
    echo "  Failed tests:"
    for f in "${FAILURES[@]}"; do
        echo "    - $f"
    done
    echo ""
    exit 1
fi

exit 0
