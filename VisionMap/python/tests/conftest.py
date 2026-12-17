import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
for _path in (ROOT, ROOT / "PythonAI"):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from VisionMap.python.axis_calibration import ExtractConfig
from VisionMap.python.ref_levels import REF_LEVELS


@pytest.fixture
def cfg() -> ExtractConfig:
    return ExtractConfig()


@pytest.fixture
def ref_levels():
    return REF_LEVELS


@pytest.fixture
def ref_image() -> Path:
    return ROOT / "magic" / "mapa até 21 dez.png"
