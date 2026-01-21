#!/usr/bin/env bash
# NeoScanner - Lint and format code
# Runs black, ruff, and mypy

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

cd "$PROJECT_ROOT"

# Activate virtual environment if not already active
if [[ -z "$VIRTUAL_ENV" ]]; then
    if [[ -f ".venv/bin/activate" ]]; then
        source .venv/bin/activate
    else
        echo "Error: Virtual environment not found. Run scripts/setup.sh first."
        exit 1
    fi
fi

# Parse arguments
FIX_MODE=false
CHECK_ONLY=false

while [[ $# -gt 0 ]]; do
    case $1 in
        --fix)
            FIX_MODE=true
            shift
            ;;
        --check)
            CHECK_ONLY=true
            shift
            ;;
        -h|--help)
            echo "Usage: $0 [OPTIONS]"
            echo ""
            echo "Options:"
            echo "  --fix     Auto-fix issues where possible"
            echo "  --check   Check only, don't modify files (for CI)"
            echo "  -h        Show this help"
            exit 0
            ;;
        *)
            echo "Unknown option: $1"
            exit 1
            ;;
    esac
done

TARGETS="app core models"

echo "NeoScanner Lint"
echo "==============="
echo ""

# Black - code formatting
echo "Running black..."
if $CHECK_ONLY; then
    black --check --diff $TARGETS
elif $FIX_MODE; then
    black $TARGETS
else
    black --check --diff $TARGETS || echo "(Run with --fix to auto-format)"
fi
echo ""

# Ruff - linting
echo "Running ruff..."
if $CHECK_ONLY; then
    ruff check $TARGETS
elif $FIX_MODE; then
    ruff check --fix $TARGETS
else
    ruff check $TARGETS || echo "(Run with --fix to auto-fix)"
fi
echo ""

# MyPy - type checking
echo "Running mypy..."
mypy $TARGETS --ignore-missing-imports || true
echo ""

echo "Lint complete!"
