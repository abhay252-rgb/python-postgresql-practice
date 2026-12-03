"""End-to-end tests of every endpoint, using the separate test database."""
import psycopg
import pytest
from fastapi.testclient import TestClient

from main import app, get_db

NEW = {"name": "Ravi Kumar", "department_id": 1, "salary": 60000, "age": 30}


def add(client, **changes):
    return client.post("/employees", json={**NEW, **changes})


def test_home(client):
    assert client.get("/").json() == {"message": "My backend is running!"}


# ---------- POST /employees ----------
def test_create_returns_201_and_full_record(client):
    response = add(client)
    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Ravi Kumar"
    assert body["department"] == "IT"
    assert body["department_id"] == 1
    assert body["salary_level"] == "high"


@pytest.mark.parametrize("salary,level", [(29999, "low"), (30000, "medium"), (45000, "medium"), (45001, "high")])
def test_create_sets_salary_level(client, salary, level):
    assert add(client, salary=salary).json()["salary_level"] == level


def test_create_trims_the_name(client):
    assert add(client, name="  Asha  ").json()["name"] == "Asha"


@pytest.mark.parametrize("bad", [
    {"salary": -5}, {"salary": 0}, {"salary": 10_000_001}, {"age": 0}, {"age": 101},
    {"name": "A"}, {"name": "   "}, {"department_id": 0}, {"salary": "lots"},
])
def test_create_rejects_bad_input(client, bad):
    assert add(client, **bad).status_code == 422


def test_create_rejects_unknown_field(client):
    assert add(client, is_admin=True).status_code == 422


def test_create_with_unknown_department_is_404_and_saves_nothing(client):
    assert add(client, department_id=99).status_code == 404
    assert client.get("/employees").json()["total"] == 0


# ---------- GET /employees (pagination) ----------
def test_list_is_empty_at_start(client):
    assert client.get("/employees").json() == {"total": 0, "limit": 10, "offset": 0, "items": []}


def test_list_pagination_and_total(client):
    for i in range(5):
        add(client, name=f"Emp {i}")
    page = client.get("/employees", params={"limit": 2, "offset": 2}).json()
    assert page["total"] == 5
    assert page["limit"] == 2 and page["offset"] == 2
    assert [e["name"] for e in page["items"]] == ["Emp 2", "Emp 3"]


def test_offset_past_the_end_gives_empty_items_but_correct_total(client):
    add(client)
    page = client.get("/employees", params={"offset": 9999}).json()
    assert page["items"] == [] and page["total"] == 1


@pytest.mark.parametrize("params", [{"limit": 0}, {"limit": 101}, {"offset": -1}])
def test_list_rejects_bad_limit_or_offset(client, params):
    assert client.get("/employees", params=params).status_code == 422


# ---------- GET /employees/search ----------
def test_search_finds_part_of_a_name_ignoring_case(client):
    add(client, name="Ravi Kumar")
    add(client, name="Sita Devi")
    names = [e["name"] for e in client.get("/employees/search", params={"name": "RAVI"}).json()]
    assert names == ["Ravi Kumar"]


def test_search_percent_sign_is_not_a_wildcard(client):
    add(client)
    assert client.get("/employees/search", params={"name": "%"}).json() == []


@pytest.mark.parametrize("name", ["", "   "])
def test_search_rejects_empty_or_blank_name(client, name):
    assert client.get("/employees/search", params={"name": name}).status_code == 422


# ---------- GET /employees/filter ----------
def test_filter_by_department(client):
    add(client, name="Ravi Kumar", department_id=1)
    add(client, name="Sita Devi", department_id=2)
    names = [e["name"] for e in client.get("/employees/filter", params={"department": "IT"}).json()]
    assert names == ["Ravi Kumar"]


def test_filter_trims_spaces_around_department(client):
    add(client, department_id=1)
    assert len(client.get("/employees/filter", params={"department": "  IT  "}).json()) == 1


@pytest.mark.parametrize("department", ["", "   "])
def test_filter_rejects_empty_or_blank_department(client, department):
    assert client.get("/employees/filter", params={"department": department}).status_code == 422


# ---------- GET /employees/filter/salary ----------
def test_filter_by_minimum_salary(client):
    add(client, name="Low Pay", salary=20000)
    add(client, name="High Pay", salary=90000)
    names = [e["name"] for e in client.get("/employees/filter/salary", params={"min_salary": 50000}).json()]
    assert names == ["High Pay"]


@pytest.mark.parametrize("value", [0, -1])
def test_minimum_salary_must_be_above_zero(client, value):
    assert client.get("/employees/filter/salary", params={"min_salary": value}).status_code == 422


# ---------- PATCH /employees/{id} ----------
def test_patch_salary_updates_salary_level(client):
    new_id = add(client, salary=20000).json()["id"]
    assert client.get("/employees").json()["items"][0]["salary_level"] == "low"
    response = client.patch(f"/employees/{new_id}", json={"salary": 90000})
    assert response.status_code == 200
    assert response.json()["salary"] == 90000
    assert response.json()["salary_level"] == "high"


def test_patch_name_keeps_salary_level(client):
    new_id = add(client, salary=20000).json()["id"]
    body = client.patch(f"/employees/{new_id}", json={"name": "Renamed"}).json()
    assert body["name"] == "Renamed"
    assert body["salary_level"] == "low"


def test_patch_department_updates_department_name(client):
    new_id = add(client).json()["id"]
    body = client.patch(f"/employees/{new_id}", json={"department_id": 2}).json()
    assert body["department"] == "HR" and body["department_id"] == 2


def test_patch_empty_body_is_400(client):
    new_id = add(client).json()["id"]
    assert client.patch(f"/employees/{new_id}", json={}).status_code == 400


@pytest.mark.parametrize("body", [{"salary": None}, {"id": 5, "salary": 1000}, {"age": 0}])
def test_patch_rejects_bad_body(client, body):
    new_id = add(client).json()["id"]
    assert client.patch(f"/employees/{new_id}", json=body).status_code == 422


def test_patch_unknown_employee_and_department_are_404(client):
    new_id = add(client).json()["id"]
    assert client.patch("/employees/999", json={"salary": 1000}).status_code == 404
    assert client.patch(f"/employees/{new_id}", json={"department_id": 99}).status_code == 404
    assert client.get("/employees").json()["items"][0]["department"] == "IT"


# ---------- DELETE /employees/{id} ----------
def test_delete_then_it_is_gone(client):
    new_id = add(client).json()["id"]
    response = client.delete(f"/employees/{new_id}")
    assert response.status_code == 200
    assert response.json()["employee"]["id"] == new_id
    assert response.json()["employee"]["department_id"] == 1
    assert client.get("/employees").json()["total"] == 0
    assert client.delete(f"/employees/{new_id}").status_code == 404


def test_delete_with_bad_id_is_422(client):
    assert client.delete("/employees/0").status_code == 422


# ---------- error handling ----------
def test_database_down_gives_503(client):
    def broken_db():
        raise psycopg.OperationalError("database is down")

    app.dependency_overrides[get_db] = broken_db
    response = client.get("/employees")
    assert response.status_code == 503
    assert "temporarily unavailable" in response.json()["detail"]


def test_unexpected_error_gives_500_without_details(client):
    def broken_db():
        raise RuntimeError("secret internal detail")

    app.dependency_overrides[get_db] = broken_db
    quiet_client = TestClient(app, raise_server_exceptions=False)
    response = quiet_client.get("/employees")
    assert response.status_code == 500
    assert response.json() == {"detail": "Internal server error"}
