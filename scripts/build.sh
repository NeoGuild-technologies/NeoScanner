#!/usr/bin/env bash
# NeoScanner - Build distributable package
# Creates wheel and source distribution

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

echo "NeoScanner Build"
echo "================"
echo ""

# Clean previous builds
echo "Cleaning previous builds..."
rm -rf dist/ build/ *.egg-info

# Check for build tools
if ! pip show build &> /dev/null; then
    echo "Installing build tools..."
    pip install build
fi

# Run lint check first (optional)
read -p "Run lint check before building? (Y/n) " -n 1 -r
echo ""
if [[ ! $REPLY =~ ^[Nn]$ ]]; then
    echo ""
    ./scripts/lint.sh --check || {
        echo ""
        echo "Warning: Lint check failed. Continue anyway? (y/N)"
        read -n 1 -r
        echo ""
        if [[ ! $REPLY =~ ^[Yy]$ ]]; then
            exit 1
        fi
    }
fi

# Build
echo ""
echo "Building package..."
python -m build

echo ""
echo "Build complete!"
echo ""
echo "Output files:"
ls -la dist/
echo ""
echo "To install locally:"
echo "  pip install dist/neoscanner-*.whl"
echo ""
echo "To upload to PyPI (if public):"
echo "  twine upload dist/*"
