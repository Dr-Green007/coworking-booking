# здесь читает данные из xlsx и импортирует в базу данных.
from datetime import datetime
from decimal import Decimal
from pathlib import Path

import pandas as pd
from sqlalchemy.orm import *

from db import (
    Amenity,
    Booking,
    BookingStatus,
    FavoriteSpace,
    Location,
    Review,
    Role,
    Space,
    SpaceAmenity,
    SpaceType,
    Tariff,
    User,
    engine,
)


def get_or_create(db, model, lookup, values=None):
    item = db.query(model).filter_by(**lookup).one_or_none()
    if item is None:
        item = model(**lookup, **(values or {}))
        db.add(item)
        db.flush()
    else:
        for key, value in (values or {}).items():
            setattr(item, key, value)
    return item


def optional_text(value):
    return None if pd.isna(value) else str(value).strip()


def parse_space_tariff(value):
    name, rate, billing = str(value).rsplit(" - ", 2)
    return name.strip(), Decimal(rate.strip()), billing.strip()


def parse_booking_tariff(value):
    name, details = str(value).split(" (", 1)
    rate, billing = details[:-1].split(" ", 1)
    return name.strip(), Decimal(rate), billing.strip()


def importing():
    workbook_dir = Path(__file__).resolve().parent
    bookings = pd.read_excel(workbook_dir / "Coworking_Bookings_import.xlsx")
    reviews = pd.read_excel(workbook_dir / "Coworking_Reviews_import.xlsx")
    users = pd.read_excel(workbook_dir / "Coworking_Users_import.xlsx")
    spaces = pd.read_excel(workbook_dir / "Coworking_Spaces_import.xlsx")

    with Session(engine) as db, db.begin():
        users_by_login = {}
        for _, row in users.iterrows():
            role = get_or_create(db, Role, {"role_name": row["Роль"]}, {})
            login = row["Логин"]
            user = get_or_create(
                db,
                User,
                {"login": login},
                {
                    "role_id": role.role_id,
                    "email": row["Email"],
                    "password_hash": row["Пароль (хэш)"],
                    "full_name": row["ФИО"],
                    "phone": row["Телефон"],
                    "registered_at": pd.to_datetime(
                        row["Дата регистрации"]
                    ).to_pydatetime(),
                    "company_status": optional_text(row["Компания / Статус"]),
                },
            )
            users_by_login[login] = user

        spaces_by_name = {}
        tariffs_by_name = {}
        for _, row in spaces.iterrows():
            location = get_or_create(
                db,
                Location,
                {
                    "location_name": row["Локация (название)"],
                    "address": row["Адрес локации"],
                },
                {"metro_distinct": optional_text(row["Метро / Район"])},
            )
            space_type = get_or_create(
                db, SpaceType, {"type_name": row["Тип места"]}
            )

            tariff_name, rate, billing = parse_space_tariff(
                row["Тариф (название - ставка - ед. тарификации)"]
            )
            tariff = get_or_create(
                db,
                Tariff,
                {
                    "tariff_name": tariff_name,
                    "rate": rate,
                    "billing_name": billing,
                },
            )
            tariffs_by_name[(tariff_name, rate, billing)] = tariff

            space_name = row["Название рабочего места"]
            space = get_or_create(
                db,
                Space,
                {"space_name": space_name},
                {
                    "location_id": location.location_id,
                    "space_type_id": space_type.space_type_id,
                    "tariff_id": tariff.tariff_id,
                    "floor_zone": row["Этаж / Зона"],
                    "capacity": int(row["Вместимость (чел.)"]),
                    "description": optional_text(row["Описание"]),
                    "photo_url": optional_text(row["Ссылка на фото"]),
                },
            )
            spaces_by_name[space_name] = space

            amenity_list = optional_text(row["Удобства (через ;)"])
            if amenity_list:
                for name in amenity_list.split(";"):
                    amenity = get_or_create(
                        db, Amenity, {"amenity_name": name.strip()}
                    )
                    link = (space.space_id, amenity.amenity_id)
                    if db.get(SpaceAmenity, link) is None:
                        db.add(SpaceAmenity(space_id=link[0], amenity_id=link[1]))

        for _, row in users.iterrows():
            login = row["Логин"]
            favorites = optional_text(row["Избранные рабочие места"])
            if not favorites:
                continue
            for name in favorites.split(";"):
                space = spaces_by_name[name.strip()]
                user = users_by_login[login]
                link = (user.user_id, space.space_id)
                if db.get(FavoriteSpace, link) is None:
                    db.add(FavoriteSpace(user_id=link[0], space_id=link[1]))

        bookings_by_number = {}
        for _, row in bookings.iterrows():
            booking_number = row["Номер брони"]
            client_login = row["Клиент (логин / ФИО)"].split(" (", 1)[0]
            client = users_by_login[client_login]
            space = spaces_by_name[row["Рабочее место"]]

            tariff_key = parse_booking_tariff(row["Тариф"])
            tariff = tariffs_by_name[tariff_key]
            if tariff.tariff_id != space.tariff_id:
                raise ValueError(f"Tariff doesn't match space for {booking_number}")

            duration = Decimal(str(row["Длительность (ч/дн)"]))
            if duration * tariff.rate != Decimal(str(row["Итоговая стоимость (руб.)"])):
                raise ValueError(f"Total cost doesn't match tariff for {booking_number}")

            status = get_or_create(
                db, BookingStatus, {"status_name": row["Статус брони"]}
            )
            manager_name = optional_text(row["Кто подтвердил (менеджер)"])
            manager_login = (
                manager_name.split(" (", 1)[0] if manager_name else None
            )
            manager = users_by_login.get(manager_login) if manager_login else None

            booking = get_or_create(
                db,
                Booking,
                {"booking_number": booking_number},
                {
                    "client_id": client.user_id,
                    "space_id": space.space_id,
                    "tariff_id": tariff.tariff_id,
                    "status_id": status.status_id,
                    "confirmed_by_id": manager.user_id if manager else None,
                    "booking_date": pd.to_datetime(
                        row["Дата бронирования"]
                    ).to_pydatetime(),
                    "start_time": datetime.combine(
                        pd.to_datetime(row["Дата бронирования"]).date(),
                        pd.to_datetime(row["Время начала"]).time(),
                    ),
                    "end_time": datetime.combine(
                        pd.to_datetime(row["Дата бронирования"]).date(),
                        pd.to_datetime(row["Время окончания"]).time(),
                    ),
                    "duration": duration,
                    "total_price": Decimal(str(row["Итоговая стоимость (руб.)"])),
                },
            )
            bookings_by_number[booking_number] = booking

        for _, row in reviews.iterrows():
            review_id = int(row["ID отзыва"])
            author = users_by_login[row["Автор отзыва (логин)"]]
            space = spaces_by_name[row["Рабочее место"]]
            booking_number = optional_text(row["Номер связанной брони"])
            booking = bookings_by_number.get(booking_number)

            values = {
                "space_id": space.space_id,
                "author_id": author.user_id,
                "booking_id": booking.booking_id if booking else None,
                "rating": int(row["Оценка (1-5)"]),
                "comment": optional_text(row["Текст отзыва"]),
                "published_at": pd.to_datetime(
                    row["Дата публикации"]
                ).to_pydatetime(),
            }
            review = db.get(Review, review_id)
            if review is None:
                db.add(Review(review_id=review_id, **values))
            else:
                for key, value in values.items():
                    setattr(review, key, value)

    print(f"Импортировано: {len(users)} пользователей, {len(spaces)} помещений, "f"{len(bookings)} бронирований, {len(reviews)} отзывов.")


if __name__ == "__main__": # почему не как в плюсах оно автоматически запускает функцию?((((
    importing()
