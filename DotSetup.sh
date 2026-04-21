#!/usr/bin/env bash

# Set Warnings
set -o errexit
set -o pipefail
set -o nounset
# set -o xtrace

# Global Variables
ts=$(date +%y-%m-%d-%H-%M)
old_bin="$HOME/bin"
bin_dir="$HOME/bin"
RUN_CONDA=false
VERBOSE=false
GET_PACKAGES=false
DOTFILES="${DOTFILES:-<GITHUB_TOKEN>}"
GH_AUTH=false


#---  FUNCTION  ----------------------------------------------------------------
#          NAME:  usage
#   DESCRIPTION:  Prints usage information and exits.
#    PARAMETERS:  None
#       RETURNS:  None
#-------------------------------------------------------------------------------
usage()
{
    echo "Usage: $0 [OPTIONS]"
    echo ""
    echo "Options:"
    echo "  -c, --conda        Install Miniconda and set up the test_env environment"
    echo "  -v, --verbose      Pass verbose flag to Hardware_scan.py (enumerate all shells)"
    echo "  -p, --get-packages Installs all packages listed in your packages.txt file"
    echo "  -g, --github       Authenticate with GitHub (uses \$DOTFILES token if set)"
    echo "  -h, --help         Show this help message and exit"
    exit 0
}


#---  FUNCTION  ----------------------------------------------------------------
#          NAME:  parse_args
#   DESCRIPTION:  Parses command-line options and sets global flags.
#    PARAMETERS:  All script arguments ($@)
#       RETURNS:  Success or Error
#-------------------------------------------------------------------------------
parse_args()
{
    while [[ $# -gt 0 ]]; do
        case "$1" in
            -c|--conda)
                RUN_CONDA=true
                shift
            ;;
            -v|--verbose)
                VERBOSE=true
                shift
            ;;
            -h|--help)
                usage
            ;;
            -p|--get-packages)
                GET_PACKAGES=true
                shift
            ;;
            -g|--github)
                GH_AUTH=true
                shift
            ;;
            *)
                echo "Unknown option: $1"
                usage
            ;;
        esac
    done
}


#---  FUNCTION  ----------------------------------------------------------------
#          NAME:  main
#   DESCRIPTION:  This is the main driver function.
#    PARAMETERS:  None
#       RETURNS:  Success or Error
#-------------------------------------------------------------------------------
hello_local_bin()
{
    local script_dir
    script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
    local dotfiles_bin="${script_dir}/bin"

    echo "Configuring your local bin"
    echo "*** Creating Link to ${bin_dir} from ${dotfiles_bin} folder"

    if [ -e "$old_bin" ] || [ -L "$old_bin" ]; then
        echo "*** Removing old Link"
        rm -rf "$old_bin"
    fi

    echo "*** Creating new Link"
    ln -sfn "$dotfiles_bin" "$HOME/bin"

    if ! grep -q 'HOME/bin' "$HOME/.bashrc" 2>/dev/null; then
        echo "*** Adding ${bin_dir} to your PATH variable in .bashrc"
        echo 'export PATH="$HOME/bin:$PATH"' >> "$HOME/.bashrc"
    fi
}

#---  FUNCTION  ----------------------------------------------------------------
#          NAME:  conda_install
#   DESCRIPTION:  Detects OS/architecture, downloads the matching Miniconda
#                 installer via wget, installs it silently, creates test_env,
#                 installs requirements.txt packages, runs task2.py, then
#                 deactivates and removes the installer.
#    PARAMETERS:  None
#       RETURNS:  Success or Error
#-------------------------------------------------------------------------------
conda_install()
{
    echo "----------------------------------------------------------------------------------"
    echo "Installing Conda Python Environment"
    
    # --- Detect OS and architecture ---
    local os arch installer_url
    os=$(uname -s)
    arch=$(uname -m)
    
    case "$os" in
        Linux)
            case "$arch" in
                x86_64)  installer_url="https://repo.anaconda.com/miniconda/Miniconda3-latest-Linux-x86_64.sh" ;;
                aarch64) installer_url="https://repo.anaconda.com/miniconda/Miniconda3-latest-Linux-aarch64.sh" ;;
                *)        echo "Unsupported Linux architecture: $arch"; return 1 ;;
            esac
        ;;
        Darwin)
            case "$arch" in
                x86_64)  installer_url="https://repo.anaconda.com/miniconda/Miniconda3-latest-MacOSX-x86_64.sh" ;;
                arm64)   installer_url="https://repo.anaconda.com/miniconda/Miniconda3-latest-MacOSX-arm64.sh" ;;
                *)        echo "Unsupported macOS architecture: $arch"; return 1 ;;
            esac
        ;;
        *)
            echo "Unsupported operating system: $os"
            return 1
        ;;
    esac
    
    echo "*** Detected OS: $os | Architecture: $arch"
    
    # --- Remove existing conda installation if present ---
    if [ -d "$HOME/miniconda" ]; then
        echo "*** Removing the conda folder"
        rm -rf "$HOME/miniconda"
    fi
    
    # --- Download installer ---
    echo "*** Downloading the conda setup script"
    wget "$installer_url" -O "$HOME/miniconda.sh"
    
    # --- Install Miniconda silently ---
    echo "*** Installing conda"
    bash "$HOME/miniconda.sh" -b -p "$HOME/miniconda"
    
    # --- Initialize conda for this shell session ---
    source "$HOME/miniconda/etc/profile.d/conda.sh"
    
    # --- Create test environment ---
    echo "*** Creating a test conda environment"
    conda create -y -n test_env python=3.11
    
    # --- Activate and install packages ---
    echo "*** Activating the test conda environment"
    conda activate test_env
    
    echo "*** Installing the test conda environment"
    pip install -r requirements.txt
    
    # --- Run verification script ---
    python task2.py
    
    # --- Deactivate and clean up ---
    echo "*** Deactivating the test conda environment"
    conda deactivate
    
    echo "*** Removing the conda setup script"
    rm -f "$HOME/miniconda.sh"
}

#---  FUNCTION  ----------------------------------------------------------------
#          NAME:  package_install
#   DESCRIPTION:  Updates apt and installs all packages listed in packages.txt.
#                 Resolves packages.txt relative to the script's own directory
#                 so the script works regardless of the caller's working directory.
#    PARAMETERS:  None
#       RETURNS:  Success or Error
#-------------------------------------------------------------------------------
package_install()
{
    echo "----------------------------------------------------------------------------------"
    echo "Installing packages from packages.txt"
    
    # Resolve packages.txt relative to this script, not the caller's CWD
    local script_dir
    script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
    local pkg_file="${script_dir}/packages.txt"
    
    # Verify the file exists before doing anything
    if [[ ! -f "$pkg_file" ]]; then
        echo "*** ERROR: packages.txt not found at ${pkg_file}"
        return 1
    fi
    
    # Parse packages into a variable first so we can validate before calling apt
    local packages
    packages=$(grep -v '^\s*#' "$pkg_file" | grep -v '^\s*$' | tr '\n' ' ')
    
    if [[ -z "$packages" ]]; then
        echo "*** ERROR: packages.txt is empty or contains only comments"
        return 1
    fi
    
    echo "*** Updating apt package list"
    # apt update exits non-zero on repo warnings (expired keys, unreachable sources)
    # which would trigger set -o errexit and kill the script before install runs.
    # Capture and report the exit code, but continue regardless.
    local update_exit=0
    sudo apt update || update_exit=$?
    if [[ $update_exit -ne 0 ]]; then
        echo "*** WARNING: apt update exited with code ${update_exit} (repo warnings) — continuing"
    fi
    
    echo "*** Installing packages"
    sudo DEBIAN_FRONTEND=noninteractive apt install -y $packages
    local install_exit=$?
    
    if [[ $install_exit -ne 0 ]]; then
        echo "*** ERROR: apt install exited with code ${install_exit} — one or more packages may have failed"
        return $install_exit
    fi
    
    echo "*** Package installation complete"

    echo "*** Verifying installation"
    local failed=0
    for pkg in $packages; do
        if dpkg -s "$pkg" &>/dev/null; then
            echo "    [OK] $pkg"
        else
            echo "    [MISSING] $pkg"
            failed=1
        fi
    done
    if [[ $failed -ne 0 ]]; then
        echo "*** WARNING: one or more packages failed verification"
        return 1
    fi
}


#---  FUNCTION  ----------------------------------------------------------------
#          NAME:  gh_auth
#   DESCRIPTION:  Authenticates to GitHub. If $DOTFILES holds a real token
#                 (i.e. not the placeholder), pipes it to gh auth login
#                 non-interactively; otherwise falls back to interactive login.
#    PARAMETERS:  None
#       RETURNS:  Success or Error
#-------------------------------------------------------------------------------
gh_auth()
{
    echo "----------------------------------------------------------------------------------"
    echo "Authenticating with GitHub"

    if ! command -v gh &>/dev/null; then
        echo "*** ERROR: gh CLI not found — install it first (e.g. sudo apt install gh)"
        return 1
    fi

    if gh auth status &>/dev/null; then
        echo "*** Already authenticated — skipping"
        return 0
    fi

    if [[ "$DOTFILES" != "<GITHUB_TOKEN>" ]]; then
        echo "*** Token found in \$DOTFILES — authenticating non-interactively"
        echo "$DOTFILES" | gh auth login --with-token
    else
        echo "*** No token set — starting interactive login"
        gh auth login
    fi
}


main()
{
    # TODO: Create a $HOME/bin folder and link it to your dotfiles/bin folder
    # Test it by calling "hello_local_bin" script
    hello_local_bin
    
    # Authenticate with GitHub (only if -g/--github flag was supplied)
    if [ "$GH_AUTH" = true ]; then
        gh_auth
    fi

    # Install Conda Python environment (only if -c/--conda flag was supplied)
    if [ "$RUN_CONDA" = true ]; then
        conda_install
    fi
    
    
    # Install everything from packages.txt on a new machine:
    if [ "$GET_PACKAGES" = true ]; then
        package_install
    fi
    
    
    # Call Python script to read system/hardware information
    echo "----------------------------------------------------------------------------------"
    echo "Running Hardware Scan"
    SCAN_FLAGS=""
    if [ "$VERBOSE" = true ]; then
        SCAN_FLAGS="--verbose"
    fi
    python3 Hardware_scan.py $SCAN_FLAGS
    if [ $? -ne 0 ]; then
        echo "*** ERROR: Hardware_scan.py exited with a non-zero return code"
        exit 1
    fi
}



############################ Main Program #####################################
parse_args "$@"
main

exit 0
