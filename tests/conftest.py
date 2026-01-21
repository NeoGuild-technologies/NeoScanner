"""
Pytest configuration and shared fixtures.
"""

import pytest
from pathlib import Path
import tempfile
import shutil


@pytest.fixture
def temp_dir():
    """Create a temporary directory for test files."""
    path = Path(tempfile.mkdtemp(prefix="neoscanner_test_"))
    yield path
    # Cleanup
    shutil.rmtree(path, ignore_errors=True)


@pytest.fixture
def sample_project_data():
    """Sample project data for testing."""
    return {
        "name": "Test Project",
        "description": "A test project for unit tests",
        "tags": ["test", "sample"],
    }


@pytest.fixture
def sample_session_data(sample_project_data):
    """Sample session data for testing."""
    from uuid import uuid4
    return {
        "project_id": uuid4(),
        "name": "Test Session",
        "description": "A test scanning session",
    }
