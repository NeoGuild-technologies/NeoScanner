#!/usr/bin/env bash
# NeoScanner - Clean build artifacts and caches
# Removes generated files, caches, and optionally the virtual environment

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

cd "$PROJECT_ROOT"

echo "NeoScanner Clean"
echo "================"
echo ""

# Parse arguments
CLEAN_VENV=false
CLEAN_ALL=false

while [[ $# -gt 0 ]]; do
    case $1 in
        --venv)
            CLEAN_VENV=true
            shift
            ;;
        --all)
            CLEAN_ALL=true
            CLEAN_VENV=true
            shift
            ;;
        -h|--help)
            echo "Usage: $0 [OPTIONS]"
            echo ""
            echo "Options:"
            echo "  --venv    Also remove virtual environment"
            echo "  --all     Remove everything (venv + user data)"
            echo "  -h        Show this help"
            exit 0
            ;;
        *)
            echo "Unknown option: $1"
            exit 1
            ;;
    esac
done

# Python cache
echo "Removing Python cache..."
find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
find . -type f -name "*.pyc" -delete 2>/dev/null || true
find . -type f -name "*.pyo" -delete 2>/dev/null || true

# Pytest cache
echo "Removing pytest cache..."
rm -rf .pytest_cache/
rm -rf .coverage
rm -rf htmlcov/

# MyPy cache
echo "Removing mypy cache..."
rm -rf .mypy_cache/

# Ruff cache
echo "Removing ruff cache..."
rm -rf .ruff_cache/

# Build artifacts
echo "Removing build artifacts..."
rm -rf dist/
rm -rf build/
rm -rf *.egg-info/

# IDE/editor files (be careful)
echo "Removing IDE caches..."
rm -rf .idea/
rm -rf .vscode/.ropeproject/

# Virtual environment
if $CLEAN_VENV; then
    echo ""
    echo "Removing virtual environment..."
    rm -rf .venv/
fi

# User data (projects, settings)
if $CLEAN_ALL; then
    echo ""
    echo "Removing user data..."
    # NeoScanner stores data in ~/.local/share/neoscanner by default
    rm -rf ~/.local/share/neoscanner/
    rm -rf ~/.config/neoscanner/
fi

echo ""
echo "Clean complete!"

if $CLEAN_VENV; then
    echo ""
    echo "Virtual environment removed. Run scripts/setup.sh to recreate."
fi
