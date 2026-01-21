#!/usr/bin/env bash
# NeoScanner - Run tests
# Executes pytest with coverage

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
COVERAGE=true
VERBOSE=false
MARKERS=""

while [[ $# -gt 0 ]]; do
    case $1 in
        --no-cov)
            COVERAGE=false
            shift
            ;;
        -v|--verbose)
            VERBOSE=true
            shift
            ;;
        -m|--marker)
            MARKERS="$2"
            shift 2
            ;;
        -h|--help)
            echo "Usage: $0 [OPTIONS] [PYTEST_ARGS...]"
            echo ""
            echo "Options:"
            echo "  --no-cov      Disable coverage reporting"
            echo "  -v, --verbose Enable verbose output"
            echo "  -m, --marker  Run tests with specific marker"
            echo "  -h            Show this help"
            echo ""
            echo "Examples:"
            echo "  $0                      Run all tests with coverage"
            echo "  $0 --no-cov             Run tests without coverage"
            echo "  $0 -m 'not slow'        Skip slow tests"
            echo "  $0 tests/test_models.py Run specific test file"
            exit 0
            ;;
        *)
            break
            ;;
    esac
done

echo "NeoScanner Tests"
echo "================"
echo ""

# Build pytest command
PYTEST_CMD="pytest"

if $VERBOSE; then
    PYTEST_CMD="$PYTEST_CMD -v"
fi

if $COVERAGE; then
    PYTEST_CMD="$PYTEST_CMD --cov=app --cov=core --cov=models --cov-report=term-missing"
fi

if [[ -n "$MARKERS" ]]; then
    PYTEST_CMD="$PYTEST_CMD -m '$MARKERS'"
fi

# Add any remaining arguments
if [[ $# -gt 0 ]]; then
    PYTEST_CMD="$PYTEST_CMD $@"
fi

echo "Running: $PYTEST_CMD"
echo ""

eval $PYTEST_CMD
