from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from uuid import uuid4

from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Employee, Gender

UPLOAD_DIR = Path("app/static/uploads")
MAX_PHOTO_SIZE_BYTES = 200 * 1024
ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp", "image/gif"}
PHONE_RE = re.compile(r"^\+?[0-9\-\s()]{7,30}$")


@dataclass(slots=True)
class EmployeeFilters:
    q: str | None = None
    genders: list[str] | None = None
    age_from: int | None = None
    age_to: int | None = None


def calculate_age(birth_date: date, today: date | None = None) -> int:
    today = today or date.today()
    age = today.year - birth_date.year
    if (today.month, today.day) < (birth_date.month, birth_date.day):
        age -= 1
    return age


def parse_birth_date(value: str) -> date:
    value = value.strip()
    formats = ("%Y-%m-%d", "%d.%m.%Y", "%d.%m.%y")
    for fmt in formats:
        try:
            parsed = datetime.strptime(value, fmt).date()
        except ValueError:
            continue

        if parsed > date.today():
            raise ValueError("Дата рождения не может быть в будущем")
        return parsed

    raise ValueError("Дата рождения должна быть в формате ГГГГ-ММ-ДД или ДД.ММ.ГГ")


def validate_employee_payload(
    *,
    last_name: str,
    first_name: str,
    middle_name: str | None,
    phone: str | None,
    birth_date: str,
    gender: str,
) -> tuple[dict, list[str]]:
    errors: list[str] = []

    last_name = last_name.strip()
    first_name = first_name.strip()
    middle_name = middle_name.strip() if middle_name else None
    phone = phone.strip() if phone else None
    gender = gender.strip()

    if not last_name:
        errors.append("Фамилия обязательна")
    if not first_name:
        errors.append("Имя обязательно")

    try:
        parsed_birth_date = parse_birth_date(birth_date)
    except ValueError as exc:
        parsed_birth_date = None
        errors.append(str(exc))

    if gender not in {Gender.male.value, Gender.female.value}:
        errors.append("Выберите пол")

    if phone and not PHONE_RE.match(phone):
        errors.append("Телефон должен содержать 7–30 символов: цифры, +, пробелы, скобки или дефисы")

    data = {
        "last_name": last_name,
        "first_name": first_name,
        "middle_name": middle_name,
        "phone": phone,
        "birth_date": parsed_birth_date,
        "gender": gender,
    }
    return data, errors


async def save_photo(photo: UploadFile | None) -> tuple[str | None, list[str]]:
    if photo is None or not photo.filename:
        return None, []

    errors: list[str] = []

    if photo.content_type not in ALLOWED_IMAGE_TYPES:
        return None, ["Фото должно быть изображением: JPG, PNG, WEBP или GIF"]

    content = await photo.read()
    if len(content) > MAX_PHOTO_SIZE_BYTES:
        errors.append("Максимальный размер фото — 200 КБ")
    if not content:
        errors.append("Фото не должно быть пустым")
    if errors:
        return None, errors

    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    extension = Path(photo.filename).suffix.lower()
    if extension not in {".jpg", ".jpeg", ".png", ".webp", ".gif"}:
        extension = ".jpg"

    filename = f"{uuid4().hex}{extension}"
    path = UPLOAD_DIR / filename
    path.write_bytes(content)
    return filename, []


def delete_photo(filename: str | None) -> None:
    if not filename:
        return
    path = UPLOAD_DIR / filename
    try:
        path.unlink(missing_ok=True)
    except OSError:
        pass


def create_employee(db: Session, data: dict, photo_filename: str | None) -> Employee:
    employee = Employee(**data, photo_filename=photo_filename)
    db.add(employee)
    db.commit()
    db.refresh(employee)
    return employee


def update_employee(
    db: Session,
    employee: Employee,
    data: dict,
    photo_filename: str | None = None,
) -> Employee:
    for key, value in data.items():
        setattr(employee, key, value)

    if photo_filename:
        delete_photo(employee.photo_filename)
        employee.photo_filename = photo_filename

    db.add(employee)
    db.commit()
    db.refresh(employee)
    return employee


def delete_employee(db: Session, employee: Employee) -> None:
    delete_photo(employee.photo_filename)
    db.delete(employee)
    db.commit()


def get_employee(db: Session, employee_id: int) -> Employee | None:
    return db.get(Employee, employee_id)


def list_employees(db: Session, filters: EmployeeFilters) -> list[Employee]:
    stmt = select(Employee).order_by(Employee.id.asc())

    if filters.genders:
        valid_genders = [g for g in filters.genders if g in {Gender.male.value, Gender.female.value}]
        if valid_genders:
            stmt = stmt.where(Employee.gender.in_(valid_genders))

    employees = list(db.scalars(stmt).all())

    q = (filters.q or "").strip().lower()
    if q:
        employees = [employee for employee in employees if _matches_query(employee, q)]

    if filters.age_from is not None:
        employees = [employee for employee in employees if calculate_age(employee.birth_date) >= filters.age_from]
    if filters.age_to is not None:
        employees = [employee for employee in employees if calculate_age(employee.birth_date) <= filters.age_to]

    return employees


def paginate(items: list[Employee], page: int, page_size: int) -> tuple[list[Employee], int, int]:
    total = len(items)
    total_pages = max((total + page_size - 1) // page_size, 1)
    page = min(max(page, 1), total_pages)
    start = (page - 1) * page_size
    end = start + page_size
    return items[start:end], page, total_pages


def _matches_query(employee: Employee, q: str) -> bool:
    fields = [
        employee.last_name,
        employee.first_name,
        employee.middle_name or "",
        employee.phone or "",
        employee.full_name,
    ]
    if any(q in field.lower() for field in fields):
        return True

    if q.isdigit():
        return calculate_age(employee.birth_date) == int(q)

    return False
