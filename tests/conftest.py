"""Shared repository and isolated-workspace fixtures for all test suites."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


@pytest.fixture()
def repository_root() -> Path:
    return ROOT


@pytest.fixture()
def workspace(tmp_path):
    from app.services import WorkspaceService
    return WorkspaceService(tmp_path)


@pytest.fixture()
def craft_service(workspace):
    from app.services import CraftService
    return CraftService(workspace)


@pytest.fixture()
def part_source() -> str:
    return """craftscript 0.3
component part(
    width: Length = 10 mm,
    height: Length = 5 mm,
    teeth: Integer = 12,
    enabled: Boolean = true,
    label: String = "demo"
) -> Part {
    output box(size: (width, 4 mm, height))
}
"""
