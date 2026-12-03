"""Tests for input validation rules. No database needed."""
import pytest
from pydantic import ValidationError

from main import EmployeeCreate, EmployeeUpdate

GOOD = {"name": "Ravi Kumar", "department_id": 1, "salary": 50000, "age": 30}


def test_valid_employee_is_accepted():
    assert EmployeeCreate(**GOOD).name == "Ravi Kumar"


def test_name_is_trimmed():
    assert EmployeeCreate(**{**GOOD, "name": "  Ravi  "}).name == "Ravi"


@pytest.mark.parametrize("field,value", [
    ("name", "   "), ("name", "A"), ("name", "x" * 51),
    ("salary", 0), ("salary", -5), ("salary", 10_000_001),
    ("age", 0), ("age", 101),
    ("department_id", 0),
])
def test_bad_values_are_rejected(field, value):
    with pytest.raises(ValidationError):
        EmployeeCreate(**{**GOOD, field: value})


def test_missing_field_is_rejected():
    data = dict(GOOD)
    del data["salary"]
    with pytest.raises(ValidationError):
        EmployeeCreate(**data)


def test_unknown_field_is_rejected():
    with pytest.raises(ValidationError):
        EmployeeCreate(**GOOD, is_admin=True)


def test_text_is_not_accepted_as_a_number():
    with pytest.raises(ValidationError):
        EmployeeCreate(**{**GOOD, "salary": "lots"})


def test_update_rejects_null():
    with pytest.raises(ValidationError):
        EmployeeUpdate(salary=None)


def test_update_rejects_unknown_field():
    with pytest.raises(ValidationError):
        EmployeeUpdate(salary=1000, id=5)


def test_update_keeps_only_sent_fields():
    assert EmployeeUpdate(salary=60000).model_dump(exclude_unset=True) == {"salary": 60000}
