from __future__ import annotations

from urllib.parse import urlencode

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Employee, Gender
from app.services.employees import (
    EmployeeFilters,
    calculate_age,
    create_employee,
    delete_employee,
    get_employee,
    list_employees,
    paginate,
    save_photo,
    update_employee,
    validate_employee_payload,
)

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")


def ru_gender(value: str | Gender) -> str:
    value = value.value if isinstance(value, Gender) else value
    return "Муж." if value == Gender.male.value else "Жен."


def ru_date(value) -> str:
    return value.strftime("%d.%m.%Y") if value else ""


templates.env.filters["age"] = calculate_age
templates.env.filters["ru_gender"] = ru_gender
templates.env.filters["ru_date"] = ru_date


@router.get("/", include_in_schema=False)
def root_redirect() -> RedirectResponse:
    return RedirectResponse(url="/employees", status_code=status.HTTP_303_SEE_OTHER)


@router.get("/employees", response_class=HTMLResponse)
def employees_list(
    request: Request,
    db: Session = Depends(get_db),
    q: str | None = Query(default=None),
    gender: list[str] | None = Query(default=None),
    age_from: int | None = Query(default=None, ge=0, le=120),
    age_to: int | None = Query(default=None, ge=0, le=120),
    page: int = Query(default=1, ge=1),
) -> HTMLResponse:
    selected_genders = gender or [Gender.male.value, Gender.female.value]
    filters = EmployeeFilters(
        q=q,
        genders=selected_genders,
        age_from=age_from,
        age_to=age_to,
    )
    employees = list_employees(db, filters)
    page_items, current_page, total_pages = paginate(employees, page=page, page_size=10)

    page_urls = {
        number: _build_page_url(request, number) for number in range(1, total_pages + 1)
    }

    return templates.TemplateResponse(
        "employees/list.html",
        {
            "request": request,
            "employees": page_items,
            "total": len(employees),
            "page": current_page,
            "total_pages": total_pages,
            "page_urls": page_urls,
            "q": q or "",
            "selected_genders": selected_genders,
            "age_from": age_from or "",
            "age_to": age_to or "",
            "Gender": Gender,
        },
    )


@router.get("/employees/new", response_class=HTMLResponse)
def employee_new(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(
        "employees/form.html",
        {
            "request": request,
            "title": "Создание сотрудника",
            "action_url": "/employees/new",
            "employee": None,
            "errors": [],
            "form": _empty_form(),
            "Gender": Gender,
        },
    )


@router.post("/employees/new", response_class=HTMLResponse)
async def employee_create(
    request: Request,
    db: Session = Depends(get_db),
    last_name: str = Form(...),
    first_name: str = Form(...),
    middle_name: str | None = Form(default=None),
    phone: str | None = Form(default=None),
    birth_date: str = Form(...),
    gender: str = Form(...),
    photo: UploadFile | None = File(default=None),
):
    data, errors = validate_employee_payload(
        last_name=last_name,
        first_name=first_name,
        middle_name=middle_name,
        phone=phone,
        birth_date=birth_date,
        gender=gender,
    )

    photo_filename: str | None = None
    if not errors:
        photo_filename, photo_errors = await save_photo(photo)
        errors.extend(photo_errors)

    if errors:
        return templates.TemplateResponse(
            "employees/form.html",
            {
                "request": request,
                "title": "Создание сотрудника",
                "action_url": "/employees/new",
                "employee": None,
                "errors": errors,
                "form": _form_from_raw(last_name, first_name, middle_name, phone, birth_date, gender),
                "Gender": Gender,
            },
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    create_employee(db, data, photo_filename)
    return RedirectResponse(url="/employees", status_code=status.HTTP_303_SEE_OTHER)


@router.get("/employees/{employee_id}/edit", response_class=HTMLResponse)
def employee_edit(request: Request, employee_id: int, db: Session = Depends(get_db)) -> HTMLResponse:
    employee = _get_employee_or_404(db, employee_id)
    return templates.TemplateResponse(
        "employees/form.html",
        {
            "request": request,
            "title": "Редактирование сотрудника",
            "action_url": f"/employees/{employee.id}/edit",
            "employee": employee,
            "errors": [],
            "form": _form_from_employee(employee),
            "Gender": Gender,
        },
    )


@router.post("/employees/{employee_id}/edit", response_class=HTMLResponse)
async def employee_update(
    request: Request,
    employee_id: int,
    db: Session = Depends(get_db),
    last_name: str = Form(...),
    first_name: str = Form(...),
    middle_name: str | None = Form(default=None),
    phone: str | None = Form(default=None),
    birth_date: str = Form(...),
    gender: str = Form(...),
    photo: UploadFile | None = File(default=None),
):
    employee = _get_employee_or_404(db, employee_id)
    data, errors = validate_employee_payload(
        last_name=last_name,
        first_name=first_name,
        middle_name=middle_name,
        phone=phone,
        birth_date=birth_date,
        gender=gender,
    )

    photo_filename: str | None = None
    if not errors:
        photo_filename, photo_errors = await save_photo(photo)
        errors.extend(photo_errors)

    if errors:
        return templates.TemplateResponse(
            "employees/form.html",
            {
                "request": request,
                "title": "Редактирование сотрудника",
                "action_url": f"/employees/{employee.id}/edit",
                "employee": employee,
                "errors": errors,
                "form": _form_from_raw(last_name, first_name, middle_name, phone, birth_date, gender),
                "Gender": Gender,
            },
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    update_employee(db, employee, data, photo_filename)
    return RedirectResponse(url="/employees", status_code=status.HTTP_303_SEE_OTHER)


@router.post("/employees/{employee_id}/delete")
def employee_delete(employee_id: int, db: Session = Depends(get_db)) -> RedirectResponse:
    employee = _get_employee_or_404(db, employee_id)
    delete_employee(db, employee)
    return RedirectResponse(url="/employees", status_code=status.HTTP_303_SEE_OTHER)


def _get_employee_or_404(db: Session, employee_id: int) -> Employee:
    employee = get_employee(db, employee_id)
    if employee is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Сотрудник не найден")
    return employee


def _build_page_url(request: Request, page: int) -> str:
    params = list(request.query_params.multi_items())
    params = [(key, value) for key, value in params if key != "page"]
    params.append(("page", str(page)))
    return f"{request.url.path}?{urlencode(params, doseq=True)}"


def _empty_form() -> dict[str, str]:
    return {
        "last_name": "",
        "first_name": "",
        "middle_name": "",
        "phone": "",
        "birth_date": "",
        "gender": "",
    }


def _form_from_employee(employee: Employee) -> dict[str, str]:
    return {
        "last_name": employee.last_name,
        "first_name": employee.first_name,
        "middle_name": employee.middle_name or "",
        "phone": employee.phone or "",
        "birth_date": employee.birth_date.isoformat(),
        "gender": employee.gender.value,
    }


def _form_from_raw(
    last_name: str,
    first_name: str,
    middle_name: str | None,
    phone: str | None,
    birth_date: str,
    gender: str,
) -> dict[str, str]:
    return {
        "last_name": last_name,
        "first_name": first_name,
        "middle_name": middle_name or "",
        "phone": phone or "",
        "birth_date": birth_date,
        "gender": gender,
    }
