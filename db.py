"""Ikki baza: FC (faqat o'qish uchun) va botning o'z bazasi."""

import re
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

NO_DEPARTMENT = "Bo'limi ko'rsatilmagan"

# Passport seriyasi kirillcha klaviaturada yozilsa ham topilsin: АВ -> AB
CYRILLIC_LOOKALIKES = str.maketrans("АВЕКМНОРСТУХ", "ABEKMHOPCTYX")


def normalize_passport(value: str) -> str:
    """'aa 123-45 67' -> 'AA1234567'"""
    return re.sub(r"[\W_]", "", value or "").upper().translate(CYRILLIC_LOOKALIKES)


@dataclass(frozen=True)
class Employee:
    passport: str
    full_name: str
    department: str
    position: str


class FCDatabase:
    """FC backend (Django) bazasi. mode=ro: bot unga hech qachon yozmaydi."""

    def __init__(self, path: str):
        self.uri = Path(path).expanduser().resolve().as_uri() + "?mode=ro"

    def employees(self) -> list[Employee]:
        with closing(sqlite3.connect(self.uri, uri=True, timeout=10)) as con:
            rows = con.execute(
                """
                SELECT e.handle, e.full_name, d.name, e.position
                FROM employees_employee e
                LEFT JOIN employees_department d ON d.id = e.department_id
                WHERE e.active = 1
                ORDER BY e.full_name
                """
            ).fetchall()
        return [
            Employee(
                normalize_passport(handle),
                (name or "").strip(),
                (department or "").strip() or NO_DEPARTMENT,
                (position or "").strip(),
            )
            for handle, name, department, position in rows
        ]

    def find(self, passport: str) -> Employee | None:
        """Bir passport bir nechta bo'limda bo'lsa, bo'limlar birlashtiriladi."""
        passport = normalize_passport(passport)
        if not passport:
            return None
        found = [e for e in self.employees() if e.passport == passport]
        if not found:
            return None
        return Employee(
            passport,
            found[0].full_name,
            ", ".join(dict.fromkeys(e.department for e in found)),
            ", ".join(dict.fromkeys(e.position for e in found if e.position)),
        )


class BotDatabase:
    def __init__(self, path: str):
        self.path = Path(path).expanduser()
        with closing(self._connect()) as con, con:
            con.execute(
                """
                CREATE TABLE IF NOT EXISTS submissions (
                    passport      TEXT PRIMARY KEY,
                    full_name     TEXT NOT NULL,
                    department    TEXT NOT NULL,
                    photo_given   INTEGER NOT NULL DEFAULT 1,
                    photo_file_id TEXT NOT NULL,
                    telegram_id   INTEGER NOT NULL,
                    created       TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
                    updated       TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
                )
                """
            )

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path, timeout=10)

    def save(self, employee: Employee, photo_file_id: str, telegram_id: int) -> None:
        with closing(self._connect()) as con, con:
            con.execute(
                """
                INSERT INTO submissions
                    (passport, full_name, department, photo_file_id, telegram_id)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(passport) DO UPDATE SET
                    full_name = excluded.full_name,
                    department = excluded.department,
                    photo_given = 1,
                    photo_file_id = excluded.photo_file_id,
                    telegram_id = excluded.telegram_id,
                    updated = datetime('now', 'localtime')
                """,
                (
                    employee.passport,
                    employee.full_name,
                    employee.department,
                    photo_file_id,
                    telegram_id,
                ),
            )

    def submitted(self) -> set[str]:
        with closing(self._connect()) as con:
            rows = con.execute("SELECT passport FROM submissions WHERE photo_given = 1")
            return {passport for (passport,) in rows}
