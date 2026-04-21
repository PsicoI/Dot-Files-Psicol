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


#---  FUNCTION  ----------------------------------------------------------------
#          NAME:  main
#   DESCRIPTION:  This is the main driver function.
#    PARAMETERS:  None
#       RETURNS:  Success or Error
#-------------------------------------------------------------------------------
hello_local_bin()
{
    
    if [ -d "$old_bin" ]; then
        echo -e "$old_bin exists!"
        echo -e "Removing old home bin folder ${old_bin}. . . "
        rm -rf old_bin
        echo -e "Building new bin folder at ${bin_dir} . . . . \n"
        mkdir -p "$bin_dir"
        
    else
        echo -e "Building new bin folder at ${bin_dir} . . . .\n"
        mkdir -p "$bin_dir"
    fi
    echo -e "---link to $bin_dir found in working directory as binlnk---"
    ln -sfn  "$HOME/bin" "./binlnk"
}

conda_install()
{
    pass
    
}


main()
{
    # TODO: Create a $HOME/bin folder and link it to your dotfiles/bin folder
    # Test it by calling "hello_local_bin" script
    hello_local_bin
    # TODO: Install Conda Python environment
    conda_install
    
    # TODO: Install build packages from list
    
    
    # TODO: Call Python Script to read system/hardware information
    # NOTE: Make sure you test exit code
    
    
    echo "To complete your GitHub Setup run the following command:"
    echo "$DOTFILES gh auth login $ts"
}



############################ Main Program #####################################
main "$@"     #remember to pass all command line args

exit 0
