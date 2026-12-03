"""Tests for the small helper functions. No database needed."""
import pytest
from fastapi import HTTPException

from main import clean_text, escape_like, get_salary_level


@pytest.mark.parametrize("salary,expected", [
    (1, "low"),
    (29999, "low"),
    (30000, "medium"),
    (45000, "medium"),
    (45001, "high"),
    (10_000_000, "high"),
])
def test_salary_level_boundaries(salary, expected):
    assert get_salary_level(salary) == expected


def test_clean_text_trims_spaces():
    assert clean_text("  ravi  ", "name") == "ravi"


@pytest.mark.parametrize("bad", ["", "   ", "\t\n"])
def test_clean_text_rejects_empty(bad):
    with pytest.raises(HTTPException) as error:
        clean_text(bad, "name")
    assert error.value.status_code == 422
    assert "name" in error.value.detail


def test_escape_like_makes_wildcards_literal():
    assert escape_like("50%_x") == "50\\%\\_x"


def test_escape_like_handles_backslash():
    assert escape_like("a\\b") == "a\\\\b"
