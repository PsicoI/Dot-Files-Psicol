#!/usr/bin/env bash

# Set Warnings
set -o errexit
set -o pipefail
set -o nounset
# set -o xtrace

# Global Variables
ts=$(date +%y-%m-%d-%H-%M)


#---  FUNCTION  ----------------------------------------------------------------
#          NAME:  main
#   DESCRIPTION:  This is the main driver function.
#    PARAMETERS:  None
#       RETURNS:  Success or Error
#-------------------------------------------------------------------------------
main()
 {
    # TODO: Create a $HOME/bin folder and link it to your dotfiles/bin folder
        # Test it by calling "hello_local_bin" script
    
    # TODO: Install Conda Python environment
        # NOTE: Make sure you test exit code

    # TODO: Install build packages from list
        # NOTE: Make sure you test exit code

    # TODO: Call Python Script to read system/hardware information
        # NOTE: Make sure you test exit code


    echo "To complete your GitHub Setup run the following commnad:"
    echo "$DOTFILES gh auth login $ts"
}



############################ Main Program #####################################
main "$@"     #remember to pass all command line args

exit 0