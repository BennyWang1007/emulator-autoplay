from pathlib import Path

import cv2
import pytest

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="session")
def load_image():
    """Load a screenshot from tests/fixtures, failing loudly when it is missing."""
    def load(relative_path: str):
        path = FIXTURES / relative_path
        image = cv2.imread(str(path))
        assert image is not None, f"Cannot read {path}"
        return image
    return load
