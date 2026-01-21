#!/bin/bash
# NeoScanner Run Script
# Activates virtual environment and runs the application

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# Check if venv exists
if [ ! -d ".venv" ]; then
    echo "Error: Virtual environment not found."
    echo "Run: python3.10 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt"
    exit 1
fi

# Activate virtual environment
source .venv/bin/activate

# Set Qt platform if needed (for Wayland/X11 compatibility)
export QT_QPA_PLATFORM="${QT_QPA_PLATFORM:-xcb}"

# Add project root to PYTHONPATH
export PYTHONPATH="$SCRIPT_DIR:$PYTHONPATH"

# Run the application
echo "Starting NeoScanner..."
python -m app.main "$@"
