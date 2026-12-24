import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "inventory.db"

EMPLOYEES = [
    "Иванова Анна",
    "Петров Сергей",
    "Сидорова Мария",
]


def get_connection():
    DATA_DIR.mkdir(exist_ok=True)
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def init_db():
    with get_connection() as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS employees (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS devices (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                inventory_number TEXT NOT NULL UNIQUE,
                name TEXT NOT NULL,
                model TEXT NOT NULL,
                serial_number TEXT NOT NULL,
                location TEXT NOT NULL,
                employee_id INTEGER NOT NULL,
                FOREIGN KEY (employee_id) REFERENCES employees(id)
            )
            """
        )
        for name in EMPLOYEES:
            connection.execute(
                "INSERT OR IGNORE INTO employees (name) VALUES (?)",
                (name,),
            )

        device_count = connection.execute("SELECT COUNT(*) FROM devices").fetchone()[0]
        if device_count == 0:
            employee_id = connection.execute(
                "SELECT id FROM employees WHERE name = ?",
                ("Иванова Анна",),
            ).fetchone()[0]
            connection.execute(
                """
                INSERT INTO devices (
                    inventory_number, name, model, serial_number, location, employee_id
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    "INV-0001",
                    "Ноутбук",
                    "Lenovo ThinkPad E14",
                    "SN-TEST-001",
                    "305",
                    employee_id,
                ),
            )
        connection.commit()


def list_employees():
    with get_connection() as connection:
        rows = connection.execute(
            "SELECT id, name FROM employees ORDER BY id"
        ).fetchall()
    return [dict(row) for row in rows]


def get_employee(employee_id):
    with get_connection() as connection:
        row = connection.execute(
            "SELECT id, name FROM employees WHERE id = ?",
            (employee_id,),
        ).fetchone()
    return dict(row) if row else None


def next_inventory_number(connection):
    row = connection.execute(
        "SELECT inventory_number FROM devices ORDER BY id DESC LIMIT 1"
    ).fetchone()
    if not row:
        return "INV-0001"
    last_number = int(row["inventory_number"].split("-")[1])
    return f"INV-{last_number + 1:04d}"


def create_device(name, model, serial_number, location, employee_id):
    with get_connection() as connection:
        inventory_number = next_inventory_number(connection)
        connection.execute(
            """
            INSERT INTO devices (
                inventory_number, name, model, serial_number, location, employee_id
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (inventory_number, name, model, serial_number, location, employee_id),
        )
        connection.commit()
    return get_device(inventory_number)


def get_device(inventory_number):
    with get_connection() as connection:
        row = connection.execute(
            """
            SELECT
                devices.inventory_number,
                devices.name,
                devices.model,
                devices.serial_number,
                devices.location,
                devices.employee_id,
                employees.name AS employee_name
            FROM devices
            JOIN employees ON employees.id = devices.employee_id
            WHERE devices.inventory_number = ?
            """,
            (inventory_number,),
        ).fetchone()
    return dict(row) if row else None


def list_devices():
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT
                devices.inventory_number,
                devices.name,
                devices.location
            FROM devices
            ORDER BY devices.id
            """
        ).fetchall()
    return [dict(row) for row in rows]


def update_device_location(inventory_number, location):
    with get_connection() as connection:
        connection.execute(
            "UPDATE devices SET location = ? WHERE inventory_number = ?",
            (location, inventory_number),
        )
        connection.commit()
    return get_device(inventory_number)


def update_device_field(inventory_number, field, value):
    allowed = {"name", "model", "serial_number", "location", "employee_id"}
    if field not in allowed:
        raise ValueError("Нельзя изменить это поле")
    with get_connection() as connection:
        connection.execute(
            f"UPDATE devices SET {field} = ? WHERE inventory_number = ?",
            (value, inventory_number),
        )
        connection.commit()
    return get_device(inventory_number)
