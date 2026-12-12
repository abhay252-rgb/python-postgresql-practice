import logging
import os
from typing import Annotated

import psycopg
from psycopg import errors as pg_errors
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Depends, Query, Path, Request
from fastapi.responses import JSONResponse

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

load_dotenv()
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("employee_api")

app = FastAPI(
    title="Employee Management API",
    description="Employee CRUD API with validation, pagination and tests.",
    version="1.0.0",
)

@app.exception_handler(psycopg.OperationalError)
async def database_unavailable(request: Request, exc: psycopg.OperationalError):
    logger.error("Database unavailable: %s", exc)
    return JSONResponse(
        status_code=503,
        content={"detail": "Database temporarily unavailable. Please try again."},
    )

@app.exception_handler(pg_errors.UniqueViolation)
async def duplicate_record(request: Request, exc: pg_errors.UniqueViolation):
    return JSONResponse(
        status_code=409,
        content={"detail": "This record already exists."},
    )

@app.exception_handler(pg_errors.ForeignKeyViolation)
async def related_record_conflict(request: Request, exc: pg_errors.ForeignKeyViolation):
    return JSONResponse(
        status_code=409,
        content={"detail": "Related record conflict. The department may not exist."},
    )

@app.exception_handler(pg_errors.CheckViolation)
async def rule_violation(request: Request, exc: pg_errors.CheckViolation):
    return JSONResponse(
        status_code=422,
        content={"detail": "A value was rejected by the database rules."},
    )

@app.exception_handler(pg_errors.NotNullViolation)
async def missing_value(request: Request, exc: pg_errors.NotNullViolation):
    return JSONResponse(
        status_code=422,
        content={"detail": "A required value is missing."},
    )

@app.exception_handler(Exception)
async def unexpected_error(request: Request, exc: Exception):
    logger.exception("Unexpected error on %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"},
    )

def get_db():
    connection = psycopg.connect(
        host=os.getenv("DB_HOST"),
        port=os.getenv("DB_PORT"),
        dbname=os.getenv("DB_NAME"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        connect_timeout=5,
    )
    try:
        yield connection
    finally:
        connection.close()

def escape_like(text: str) -> str:
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")

def clean_text(value: str, field_name: str) -> str:
    value = value.strip()
    if not value:
        raise HTTPException(
            status_code=422,
            detail=f"{field_name} cannot be empty"
        )
    return value

def get_salary_level(salary: int) -> str:
    if salary < 30000:
        return "low"
    if salary <= 45000:
        return "medium"
    return "high"

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=50)]

class EmployeeCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: Name
    department_id: int = Field(gt=0)
    salary: int = Field(gt=0, le=10_000_000)
    age: int = Field(gt=0, le=100)

class EmployeeUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: Name | None = None
    department_id: int | None = Field(default=None, gt=0)
    salary: int | None = Field(default=None, gt=0, le=10_000_000)
    age: int | None = Field(default=None, gt=0, le=100)

    @model_validator(mode="after")
    def no_nulls(self):
        nulls = [f for f in self.model_fields_set if getattr(self, f) is None]
        if nulls:
            raise ValueError("Fields cannot be null")
        return self

class EmployeeOut(BaseModel):
    id: int
    name: str
    department: str | None = None
    salary: int
    age: int
    salary_level: str | None = None

class EmployeeFull(EmployeeOut):
    department_id: int

class DeleteOut(BaseModel):
    message: str
    employee: EmployeeFull

class EmployeePage(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[EmployeeOut]

@app.get("/")
def home():
    return {"message": "My backend is running!"}

@app.get("/employees", response_model=EmployeePage)
def get_employees(
    limit: Annotated[int, Query(gt=0, le=100)] = 10,
    offset: Annotated[int, Query(ge=0)] = 0,
    db=Depends(get_db)
):
    with db.cursor() as cursor:
        cursor.execute("SELECT COUNT(*) FROM employees")
        total = cursor.fetchone()[0]
        cursor.execute(
            """
            SELECT 
                e.id,
                e.name,
                d.name AS department_name,
                e.salary,
                e.age,
                e.salary_level
                FROM employees AS e
                LEFT JOIN departments AS d
                ON e.department_id = d.id
                ORDER BY e.id
                LIMIT %s OFFSET %s
                """,
                (limit, offset)
            )
        rows = cursor.fetchall()
    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "items": [
           {
                "id": row[0],
                "name": row[1],
                "department": row[2],
                "salary": row[3],
                "age": row[4],
                "salary_level": row[5]
           }
           for row in rows
       ],
    }

@app.get("/employees/search", response_model=list[EmployeeOut])
def search_employee(name: Annotated[str, Query(min_length=1, max_length=50)], db=Depends(get_db)):
    name = clean_text(name, "name")
    with db.cursor() as cursor:
        cursor.execute("""
                SELECT
                e.id,
                e.name,
                d.name AS department_name,
                e.salary,
                e.age,
                e.salary_level
                FROM employees AS e
                LEFT JOIN departments AS d
                ON e.department_id = d.id
                WHERE e.name ILIKE %s
                ORDER BY e.id
                """,
                (f"%{escape_like(name)}%",)
          )
        rows = cursor.fetchall()
    return [
        {
            "id": row[0],
            "name": row[1],
            "department": row[2],
            "salary": row[3],
            "age": row[4],
            "salary_level": row[5]
        }
        for row in rows
    ]

@app.get("/employees/filter", response_model=list[EmployeeOut])
def filter_employees(department: Annotated[str, Query(min_length=1, max_length=50)], db=Depends(get_db)):
    department = clean_text(department, "department")
    with db.cursor() as cursor:
        cursor.execute(
            """
            SELECT
                e.id,
                e.name,
                d.name AS department_name,
                e.salary,
                e.age,
                e.salary_level
                FROM employees AS e
                LEFT JOIN departments AS d
                ON e.department_id = d.id
                WHERE d.name = %s
                ORDER BY e.id
                """,
                (department,)
        )
        rows = cursor.fetchall()
    return [
        {
            "id": row[0],
            "name": row[1],
            "department": row[2],
            "salary": row[3],
            "age": row[4],
            "salary_level": row[5]
        }
        for row in rows
    ]

@app.get("/employees/filter/salary", response_model=list[EmployeeOut])
def filter_employees_by_salary(min_salary: Annotated[int, Query(gt=0)], db=Depends(get_db)):
    with db.cursor() as cursor:
        cursor.execute(
            """
            SELECT
            e.id,
            e.name,
            d.name AS department_name,
            e.salary,
            e.age,
            e.salary_level
            FROM employees AS e
            LEFT JOIN departments AS d
            ON e.department_id = d.id
            WHERE e.salary >= %s
            ORDER BY e.id
            """,
            (min_salary,)
        )
        rows = cursor.fetchall()
    return [
        {
            "id": row[0],
            "name": row[1],
            "department": row[2],
            "salary": row[3],
            "age": row[4],
            "salary_level": row[5]
        }
        for row in rows
    ]

@app.post("/employees", status_code=201, response_model=EmployeeFull)
def create_employee(employee: EmployeeCreate, db=Depends(get_db)):
    with db.transaction():
        with db.cursor() as cursor:
            cursor.execute(
                """
                SELECT name
                FROM departments
                WHERE id = %s
                """,
                (employee.department_id,)
            )
            department = cursor.fetchone()
            if department is None:
                raise HTTPException(
                    status_code=404,
                    detail="Department not found",
                )

            cursor.execute(
                """
                INSERT INTO employees
                (name, department, department_id, salary, age, salary_level)
                VALUES (%s, %s, %s, %s, %s, %s)
                RETURNING id, name, department, department_id,
                salary, age, salary_level
                """,
               (
                   employee.name,
                   department[0],
                   employee.department_id,
                   employee.salary,
                   employee.age,
                   get_salary_level(employee.salary)
                )
            )
            row = cursor.fetchone()
        return {
            "id": row[0],
            "name": row[1],
            "department": row[2],
            "department_id": row[3],
            "salary": row[4],
            "age": row[5],
            "salary_level": row[6]
        }

@app.patch("/employees/{employee_id}", response_model=EmployeeFull)
def update_employee(
    employee_id: Annotated[int, Path(gt=0)],
    employee: EmployeeUpdate, 
    db=Depends(get_db)
):
    updates = employee.model_dump(exclude_unset=True)

    if not updates:
        raise HTTPException(
            status_code=400,
            detail="At least one field is required",
        )
    allowed_fields = {"name", "department_id", "salary", "age"}
    if not set(updates.keys()).issubset(allowed_fields):
        raise HTTPException(
            status_code=400,
            detail="Invalid fields provided"
        )
    with db.transaction():
        with db.cursor() as cursor:
            if "department_id" in updates:
                cursor.execute(
                    "SELECT name FROM departments WHERE id = %s",
                    (updates["department_id"],),
                )
                department = cursor.fetchone()

                if department is None:
                    raise HTTPException(
                        status_code=404,
                        detail="Department not found",
                    )

                updates["department"] = department[0]

            if "salary" in updates:
                updates["salary_level"] = get_salary_level(updates["salary"])

            set_clauses = []
            values = []

            for field, value in updates.items():
                set_clauses.append(f"{field} = %s")
                values.append(value)

            values.append(employee_id)

            cursor.execute(
                f"""
                UPDATE employees
                SET {", ".join(set_clauses)}
                WHERE id = %s
                RETURNING id, name, department, department_id, salary, age, salary_level
                """,
                values,
            )

            row = cursor.fetchone()

            if row is None:
                raise HTTPException(
                    status_code=404,
                    detail="Employee not found",
                )

            return {
                "id": row[0],
                "name": row[1],
                "department": row[2],
                "department_id": row[3],
                "salary": row[4],
                "age": row[5],
                "salary_level": row[6]
            }
        
@app.delete("/employees/{employee_id}", response_model=DeleteOut)
def delete_employee(employee_id: Annotated[int, Path(gt=0)], db=Depends(get_db)):
    with db.transaction():
        with db.cursor() as cursor:
            cursor.execute(
                """
                DELETE FROM employees
                WHERE id = %s
                RETURNING id, name, department, department_id, salary, age, salary_level
                """,
                (employee_id,)
            )
            row = cursor.fetchone()
            if row is None:
                raise HTTPException(
                    status_code=404,
                    detail="Employee not found"
                )
            return {
                "message": "Employee deleted successfully",
                "employee": {
                    "id": row[0],
                    "name": row[1],
                    "department": row[2],
                    "department_id": row[3],
                    "salary": row[4],
                    "age": row[5],
                    "salary_level": row[6]
                }
            }
        

