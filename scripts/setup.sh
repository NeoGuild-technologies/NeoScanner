#!/usr/bin/env bash
# NeoScanner - First-time setup script
# Creates virtual environment and installs all dependencies

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
VENV_DIR="$PROJECT_ROOT/.venv"

cd "$PROJECT_ROOT"

echo "NeoScanner Setup"
echo "================"
echo ""

# Check Python version
PYTHON_CMD=""
for cmd in python3.10 python3.11 python3.12 python3; do
    if command -v "$cmd" &> /dev/null; then
        version=$("$cmd" -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')")
        major=$(echo "$version" | cut -d. -f1)
        minor=$(echo "$version" | cut -d. -f2)
        if [[ "$major" -eq 3 && "$minor" -ge 10 && "$minor" -lt 13 ]]; then
            PYTHON_CMD="$cmd"
            echo "Found compatible Python: $cmd (version $version)"
            break
        fi
    fi
done

if [[ -z "$PYTHON_CMD" ]]; then
    echo "Error: Python 3.10, 3.11, or 3.12 is required (Open3D doesn't support 3.13+)"
    echo "Please install a compatible Python version."
    exit 1
fi

# Create virtual environment
if [[ -d "$VENV_DIR" ]]; then
    echo ""
    echo "Virtual environment already exists at $VENV_DIR"
    read -p "Do you want to recreate it? (y/N) " -n 1 -r
    echo ""
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        echo "Removing existing virtual environment..."
        rm -rf "$VENV_DIR"
    else
        echo "Using existing virtual environment."
    fi
fi

if [[ ! -d "$VENV_DIR" ]]; then
    echo ""
    echo "Creating virtual environment..."
    "$PYTHON_CMD" -m venv "$VENV_DIR"
fi

# Activate virtual environment
source "$VENV_DIR/bin/activate"

# Upgrade pip
echo ""
echo "Upgrading pip..."
pip install --upgrade pip

# Install dependencies
echo ""
echo "Installing dependencies from requirements.txt..."
pip install -r requirements.txt

# Install dev dependencies
echo ""
read -p "Install development dependencies? (Y/n) " -n 1 -r
echo ""
if [[ ! $REPLY =~ ^[Nn]$ ]]; then
    echo "Installing dev dependencies..."
    pip install -e ".[dev]"
fi

# Install OAK-D support (optional)
echo ""
read -p "Install OAK-D camera support (depthai)? (y/N) " -n 1 -r
echo ""
if [[ $REPLY =~ ^[Yy]$ ]]; then
    echo "Installing OAK-D support..."
    pip install -e ".[oak]"
fi

echo ""
echo "Setup complete!"
echo ""
echo "To activate the environment:"
echo "  source .venv/bin/activate"
echo ""
echo "To run NeoScanner:"
echo "  ./run.sh"
echo ""
