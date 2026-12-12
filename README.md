# Employee Management API

A small REST API for managing employees and their departments, built with FastAPI and PostgreSQL.

![API docs](docs/api-docs.png)

I started this as a basic CRUD practice project and then spent time making it behave like a real backend: checking every input, returning proper error codes, adding pagination, putting rules in the database itself, and covering it with automated tests.

## What it can do

- Add, list, search, filter, update and delete employees
- Work out a salary level (low / medium / high) automatically
- Return lists in pages, with the total count included
- Reject bad input with a clear message instead of crashing
- Run its tests against a separate database, so real data is never touched

## Quick start

You need Python 3.10+ and a running PostgreSQL.

```
git clone https://github.com/abhay252-rgb/python-postgresql-practice.git
cd python-postgresql-practice
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Create a database, then run the SQL from the "Database" section below.

Copy `.env.example` to `.env` and put in your own PostgreSQL details. The `.env` file is ignored by Git, so your password stays on your machine.

Start the server:

```
uvicorn main:app --reload
```

Open http://127.0.0.1:8000/docs. FastAPI gives you a page there where you can try every endpoint.

## Endpoints

| Method | Path | Purpose |
|--------|------|---------|
| GET | `/` | Check the API is running |
| GET | `/employees?limit=10&offset=0` | List employees, one page at a time |
| GET | `/employees/search?name=ravi` | Search by part of a name, ignoring case |
| GET | `/employees/filter?department=IT` | Employees in one department |
| GET | `/employees/filter/salary?min_salary=50000` | Employees earning at least this much |
| POST | `/employees` | Add an employee |
| PATCH | `/employees/{id}` | Change only the fields you send |
| DELETE | `/employees/{id}` | Delete an employee and return what was deleted |

Creating an employee:

```json
POST /employees
{
  "name": "Ravi Kumar",
  "department_id": 1,
  "salary": 60000,
  "age": 30
}
```

Response (`201 Created`):

```json
{
  "id": 1,
  "name": "Ravi Kumar",
  "department": "IT",
  "salary": 60000,
  "age": 30,
  "salary_level": "high",
  "department_id": 1
}
```

A list response looks like this, so a client always knows how much data exists:

```json
{
  "total": 25,
  "limit": 10,
  "offset": 0,
  "items": [ ... ]
}
```

## Rules the API enforces

- **Name:** 2 to 50 characters. Spaces at the start and end are removed.
- **Salary:** above 0 and at most 10,000,000.
- **Age:** 1 to 100.
- **Department:** must exist, otherwise 404.
- **Search and filter text:** cannot be empty or just spaces.
- **limit:** 1 to 100. **offset:** 0 or more.
- Extra fields in a request are rejected, not silently ignored.

Salary level: below 30,000 is `low`, 30,000 to 45,000 is `medium`, above 45,000 is `high`. It is recalculated whenever the salary changes.

## Errors

Every error comes back as `{"detail": "message"}`.

| Code | Meaning |
|------|---------|
| 400 | PATCH request with nothing to update |
| 404 | Employee or department not found |
| 409 | Duplicate value, or a foreign key conflict |
| 422 | Input failed validation |
| 500 | Unexpected error. Details go to the server log, not to the user |
| 503 | Database is not reachable right now |

## Database

```sql
CREATE TABLE departments (
    id integer NOT NULL PRIMARY KEY,
    name varchar NOT NULL,
    CONSTRAINT departments_name_unique UNIQUE (name)
);

CREATE TABLE employees (
    id serial PRIMARY KEY,
    name varchar NOT NULL,
    department varchar NOT NULL,
    salary integer NOT NULL,
    age integer NOT NULL,
    department_id integer NOT NULL,
    salary_level varchar(20),
    CONSTRAINT fk_employee_department FOREIGN KEY (department_id) REFERENCES departments (id),
    CONSTRAINT employees_name_length CHECK (length(btrim(name)) BETWEEN 2 AND 50),
    CONSTRAINT employees_salary_positive CHECK (salary > 0),
    CONSTRAINT employees_age_range CHECK (age BETWEEN 1 AND 100)
);

CREATE INDEX idx_employees_department_id ON employees (department_id);

INSERT INTO departments (id, name) VALUES (1, 'IT'), (2, 'HR');
```

The same rules are checked twice: once in the API (for friendly messages) and once in the database (so bad data can't get in any other way).

## Tests

The tests use their own database. Create it once:

```sql
CREATE DATABASE backend_practice_test;
```

Then run:

```
pytest -v
```

They cover validation, every endpoint, salary level edge cases (like 29,999 vs 30,000), pagination, and what happens when the database is down. Before each test the test database is reset, and pytest refuses to run if the database name doesn't contain "test".

## What I learned building this

- Validating input at the edge (Pydantic) and again in the database (constraints) catches different kinds of mistakes.
- Raw database errors should never reach the user. Each one maps to a clear status code instead.
- Pagination needs a total count, or the client can't tell when to stop.
- Writing tests found bugs I had missed by clicking around in `/docs`.
- Credentials belong in environment variables, never in the code or the repository.

## Next steps

- Connection pooling
- Pagination on search and filter
- Login and authentication

## Author

Abhay Singh
