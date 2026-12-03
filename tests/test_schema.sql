CREATE TABLE IF NOT EXISTS departments (
    id integer NOT NULL PRIMARY KEY,
    name varchar NOT NULL,
    CONSTRAINT departments_name_unique UNIQUE (name)
);

CREATE TABLE IF NOT EXISTS employees (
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

CREATE INDEX IF NOT EXISTS idx_employees_department_id ON employees (department_id);
