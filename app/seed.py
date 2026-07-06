from __future__ import annotations

from datetime import date

from app.db import Base, SessionLocal, engine
from app.models import Employee, Gender


def main() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        exists = db.query(Employee).first()
        if exists:
            print("Данные уже есть, seed не выполнен")
            return

        db.add_all(
            [
                Employee(
                    last_name="Иванов",
                    first_name="Петр",
                    middle_name="Петрович",
                    phone="+79254455667",
                    birth_date=date(2006, 2, 10),
                    gender=Gender.male,
                ),
                Employee(
                    last_name="Петров",
                    first_name="Петр",
                    middle_name="Олегович",
                    phone="+79254455667",
                    birth_date=date(2000, 6, 17),
                    gender=Gender.female,
                ),
            ]
        )
        db.commit()
        print("Добавлены тестовые сотрудники")
    finally:
        db.close()


if __name__ == "__main__":
    main()
