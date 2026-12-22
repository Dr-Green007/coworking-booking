# server.py — REST API + раздача HTML-клиента
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import hashlib
import secrets
from pathlib import Path
from typing import Optional
from urllib.parse import urlsplit

from fastapi import FastAPI, Request, Form, HTTPException, Depends
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from passlib.hash import bcrypt
from sqlalchemy import func
from sqlalchemy.orm import Session

from db import (
    engine, User, Role, AuthToken, Space, SpaceType, Location, Tariff, Amenity,
    SpaceAmenity, Booking, BookingStatus, Review,
)
import schemas

BASE_DIR = Path(__file__).parent
templates = Jinja2Templates(directory=str(BASE_DIR / "client" / "templates"))

app = FastAPI(
    title="CoworkHub API",
    description="API системы бронирования коворкингов",
    version="1.0.0",
)
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "client" / "static")), name="static")


def get_db():
    with Session(engine) as db:
        yield db


def utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def resolve_space_photo(photo_url: Optional[str]) -> Optional[str]:
    if not photo_url:
        return photo_url

    image_name = Path(urlsplit(photo_url).path).stem
    local_image = BASE_DIR / "client" / "static" / "img" / f"{image_name}.png"
    if local_image.is_file():
        return f"/static/img/{local_image.name}"
    return photo_url


def create_auth_token(db: Session, user_id: int) -> str:
    token = secrets.token_urlsafe(32)
    db.add(AuthToken(
        user_id=user_id,
        token=hash_token(token),
        expires_at=utc_now() + timedelta(days=30),
    ))
    return token


def get_auth_token(db: Session, token: str):
    token_record = db.query(AuthToken).filter_by(
        token=hash_token(token)
    ).first()
    if not token_record or token_record.expires_at <= utc_now():
        return None
    return token_record


def revoke_auth_token(db: Session, token: str) -> None:
    token_record = get_auth_token(db, token)
    if token_record:
        token_record.expires_at = utc_now()
        db.commit()


def current_user(request: Request, db: Session = Depends(get_db)):
    token = request.cookies.get("auth_token")
    if not token:
        return None
    token_record = get_auth_token(db, token)
    if not token_record:
        return None
    return db.get(User, token_record.user_id)


def set_auth_cookie(response: RedirectResponse, token: str) -> None:
    response.set_cookie(
        "auth_token",
        token,
        max_age=30 * 24 * 60 * 60,
        httponly=True,
        samesite="lax",
    )


# СТРАНИЦЫ 

@app.get("/", response_class=HTMLResponse, tags=["pages"], summary="Главная")
def index(request: Request, user=Depends(current_user)):
    if not user:
        return RedirectResponse("/login")
    return RedirectResponse("/catalog")


@app.get("/login", response_class=HTMLResponse, tags=["pages"], summary="Страница входа")
def login_page(request: Request):
    return templates.TemplateResponse(request, "login.html", {})


@app.post("/login", tags=["auth"], summary="Вход в систему")
def login(
    request: Request,
    login: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(
        (User.login == login) | (User.email == login)
    ).first()
    if not user or not bcrypt.verify(password, user.password_hash):
        return templates.TemplateResponse(
            request, "login.html", {"error": "Неверный логин или пароль"}, status_code=400
        )
    token = create_auth_token(db, user.user_id)
    db.commit()
    resp = RedirectResponse("/catalog", status_code=303)
    set_auth_cookie(resp, token)
    return resp


@app.post("/register", tags=["auth"], summary="Регистрация")
def register(
    request: Request,
    login: str = Form(...),
    full_name: str = Form(...),
    email: str = Form(...),
    password: str = Form(...),
    phone: str = Form(...),
    company: str = Form(""),
    db: Session = Depends(get_db),
):
    if len(password) < 8:
        return templates.TemplateResponse(
            request, "login.html", {"error": "Пароль минимум 8 символов"}, status_code=400
        )
    if "@" not in email or "." not in email:
        return templates.TemplateResponse(
            request, "login.html", {"error": "Некорректный email"}, status_code=400
        )
    if len(login) < 3:
        return templates.TemplateResponse(
            request, "login.html", {"error": "Логин минимум 3 символа"}, status_code=400
        )
    if db.query(User).filter(
        (User.email == email) | (User.login == login)
    ).first():
        return templates.TemplateResponse(
            request, "login.html", {"error": "Такой логин или email уже существует"}, status_code=400
        )

    role = db.query(Role).filter_by(role_name="авторизованный клиент").first()
    if not role:
        role = Role(role_name="авторизованный клиент")
        db.add(role)
        db.flush()

    user = User(
        role_id=role.role_id,
        login=login,
        email=email,
        password_hash=bcrypt.hash(password),
        full_name=full_name,
        phone=phone,
        company_status=company or None,
    )
    db.add(user)
    db.flush()

    token = create_auth_token(db, user.user_id)
    db.commit()

    resp = RedirectResponse("/catalog", status_code=303)
    set_auth_cookie(resp, token)
    return resp


@app.get("/guest", tags=["auth"], summary="Войти как гость")
def guest(request: Request, db: Session = Depends(get_db)):
    token = request.cookies.get("auth_token")
    if token:
        revoke_auth_token(db, token)
    resp = RedirectResponse("/catalog", status_code=303)
    resp.delete_cookie("auth_token")
    return resp


@app.get("/logout", tags=["auth"], summary="Выйти")
def logout(request: Request, db: Session = Depends(get_db)):
    token = request.cookies.get("auth_token")
    if token:
        revoke_auth_token(db, token)
    resp = RedirectResponse("/login", status_code=303)
    resp.delete_cookie("auth_token")
    return resp


# КАТАЛОГ 

@app.get("/catalog", response_class=HTMLResponse, tags=["pages"], summary="Каталог (страница)")
def catalog_page(request: Request, user=Depends(current_user), db: Session = Depends(get_db)):
    types = [t.type_name for t in db.query(SpaceType).all()]
    amenities = [a.amenity_name for a in db.query(Amenity).all()]
    return templates.TemplateResponse(
        request, "catalog.html", {"user": user, "types": types, "amenities": amenities}
    )


@app.get(
    "/api/spaces",
    response_model=schemas.SpaceListResponse,
    tags=["catalog"],
    summary="Список помещений с фильтрами",
    description="Возвращает каталог с поиском по названию/описанию, фильтром по типу и удобству, сортировкой.",
)
def api_spaces(
    q: str = "",
    type_: str = "",
    amenity: str = "",
    sort: str = "name",
    db: Session = Depends(get_db),
):
    query = db.query(Space).join(SpaceType).join(Location).join(Tariff)
    if q:
        query = query.filter(
            Space.space_name.ilike(f"%{q}%") | Space.description.ilike(f"%{q}%")
        )
    if type_:
        query = query.filter(SpaceType.type_name == type_)
    if amenity:
        query = query.join(SpaceAmenity).join(Amenity).filter(
            Amenity.amenity_name == amenity
        )
    if sort == "price_asc":
        query = query.order_by(Tariff.rate.asc())
    elif sort == "price_desc":
        query = query.order_by(Tariff.rate.desc())
    elif sort == "capacity":
        query = query.order_by(Space.capacity.desc())
    else:
        query = query.order_by(Space.space_name.asc())

    result = []
    for s in query.all():
        avg = db.query(func.avg(Review.rating)).filter(
            Review.space_id == s.space_id
        ).scalar()
        result.append(schemas.SpaceCard(
            space_id=s.space_id,
            name=s.space_name,
            type=s.space_type.type_name,
            location=s.location.location_name,
            capacity=s.capacity,
            photo=resolve_space_photo(s.photo_url),
            tariff_name=s.tariff.tariff_name,
            rate=float(s.tariff.rate),
            billing=s.tariff.billing_name,
            avg_rating=round(float(avg), 1) if avg else None,
        ))
    return schemas.SpaceListResponse(spaces=result)


# СТРАНИЦА МЕСТА

@app.get("/space/{space_id}", response_class=HTMLResponse, tags=["pages"], summary="Страница места")
def space_page(space_id: int, request: Request, user=Depends(current_user), db: Session = Depends(get_db)):
    space = db.get(Space, space_id)
    if not space:
        raise HTTPException(404, "Помещение не найдено")
    return templates.TemplateResponse(
        request, "space.html", {"user": user, "space_id": space_id}
    )


@app.get(
    "/api/space/{space_id}",
    response_model=schemas.SpaceDetailResponse,
    tags=["spaces"],
    summary="Детали рабочего места",
    description="Возвращает карточку помещения: описание, удобства, тариф, отзывы, занятые интервалы на 14 дней.",
)
def api_space(space_id: int, db: Session = Depends(get_db)):
    s = db.get(Space, space_id)
    if not s:
        raise HTTPException(404, "Помещение не найдено")
    reviews = [
        schemas.ReviewItem(
            id=r.review_id,
            author=db.get(User, r.author_id).full_name if db.get(User, r.author_id) else "Аноним",
            rating=r.rating,
            comment=r.comment,
            date=r.published_at.strftime("%d.%m.%Y") if r.published_at else "",
        )
        for r in db.query(Review).filter(Review.space_id == space_id).all()
    ]
    now = datetime.now()
    end = now + timedelta(days=14)
    cancelled = db.query(BookingStatus).filter_by(status_name="Отменена").first()
    bookings = db.query(Booking).filter(
        Booking.space_id == space_id,
        Booking.end_time >= now,
        Booking.start_time <= end,
    )
    if cancelled:
        bookings = bookings.filter(Booking.status_id != cancelled.status_id)
    busy = [
        schemas.BusyInterval(start=b.start_time.isoformat(), end=b.end_time.isoformat())
        for b in bookings.all()
    ]
    return schemas.SpaceDetailResponse(
        space_id=s.space_id,
        name=s.space_name,
        description=s.description,
        photo=resolve_space_photo(s.photo_url),
        floor=s.floor_zone,
        capacity=s.capacity,
        location=s.location.location_name,
        address=s.location.address,
        metro=s.location.metro_distinct,
        tariff=schemas.TariffInfo(
            name=s.tariff.tariff_name,
            rate=float(s.tariff.rate),
            billing=s.tariff.billing_name,
        ),
        amenities=[a.amenity_name for a in s.amenities],
        reviews=reviews,
        avg_rating=round(sum(r.rating for r in reviews) / len(reviews), 1) if reviews else None,
        busy=busy,
    )


# БРОНИРОВАНИЕ 

@app.post(
    "/api/book",
    response_model=schemas.BookingCreateResponse,
    tags=["bookings"],
    summary="Создать бронь",
    description="Создаёт бронь с проверкой пересечений и расчётом стоимости по тарифу.",
)
def api_book(payload: schemas.BookingCreate, user=Depends(current_user), db: Session = Depends(get_db)):
    if not user:
        raise HTTPException(401, "Требуется авторизация")
    start, end = payload.start, payload.end
    if end <= start:
        raise HTTPException(400, "Некорректный интервал")
    space = db.get(Space, payload.space_id)
    if not space:
        raise HTTPException(404, "Помещение не найдено")
    cancelled = db.query(BookingStatus).filter_by(status_name="Отменена").first()
    overlap = db.query(Booking).filter(
        Booking.space_id == payload.space_id,
        Booking.start_time < end,
        Booking.end_time > start,
    )
    if cancelled:
        overlap = overlap.filter(Booking.status_id != cancelled.status_id)
    if overlap.first():
        raise HTTPException(409, "Время уже занято")

    hours = Decimal((end - start).total_seconds()) / Decimal(3600)
    duration = Decimal(1) if space.tariff.billing_name == "руб/день" else hours
    total = (duration * space.tariff.rate).quantize(Decimal("0.01"))

    count = db.query(Booking).count() + 1
    booking_number = f"BK-{datetime.now().year}-{count:03d}"
    status = db.query(BookingStatus).filter_by(status_name="Ожидает подтверждения").first()
    if not status:
        status = BookingStatus(status_name="Ожидает подтверждения")
        db.add(status)
        db.flush()
    booking = Booking(
        booking_number=booking_number,
        client_id=user.user_id,
        space_id=payload.space_id,
        tariff_id=space.tariff_id,
        status_id=status.status_id,
        booking_date=datetime.now(),
        start_time=start,
        end_time=end,
        duration=duration,
        total_price=total,
    )
    db.add(booking)
    db.commit()
    return schemas.BookingCreateResponse(
        booking_number=booking_number, total=float(total), id=booking.booking_id
    )


@app.post(
    "/api/cancel/{booking_id}",
    response_model=schemas.CancelResponse,
    tags=["bookings"],
    summary="Отменить бронь",
)
def api_cancel(booking_id: int, user=Depends(current_user), db: Session = Depends(get_db)):
    if not user:
        raise HTTPException(401)
    booking = db.get(Booking, booking_id)
    if not booking:
        raise HTTPException(404)
    if booking.client_id != user.user_id and (not user.role or user.role.role_name != "администратор"):
        raise HTTPException(403)
    cancelled = db.query(BookingStatus).filter_by(status_name="Отменена").first()
    booking.status_id = cancelled.status_id
    db.commit()
    return schemas.CancelResponse(ok=True)


# ЛК 

@app.get("/profile", response_class=HTMLResponse, tags=["pages"], summary="Личный кабинет")
def profile_page(request: Request, user=Depends(current_user)):
    if not user:
        return RedirectResponse("/login")
    return templates.TemplateResponse(request, "profile.html", {"user": user})


@app.get("/api/me", response_model=schemas.UserProfile, tags=["profile"], summary="Мой профиль")
def api_me(user=Depends(current_user), db: Session = Depends(get_db)):
    if not user:
        raise HTTPException(401)
    return schemas.UserProfile(
        user_id=user.user_id,
        login=user.login,
        full_name=user.full_name,
        email=user.email,
        phone=user.phone,
        company=user.company_status,
        role=user.role.role_name if user.role else None,
    )


@app.put("/api/me", response_model=schemas.UserProfile, tags=["profile"], summary="Обновить профиль")
def api_me_update(payload: dict, user=Depends(current_user), db: Session = Depends(get_db)):
    if not user:
        raise HTTPException(401)

    new_login = (payload.get("login") or "").strip()
    new_email = (payload.get("email") or "").strip()
    new_full_name = (payload.get("full_name") or "").strip()
    new_phone = (payload.get("phone") or "").strip()
    new_company = (payload.get("company") or "").strip() or None

    if new_login and len(new_login) < 3:
        raise HTTPException(400, "Логин минимум 3 символа")
    if new_email and ("@" not in new_email or "." not in new_email):
        raise HTTPException(400, "Некорректный email")

    if new_login and new_login != user.login:
        if db.query(User).filter(User.login == new_login).first():
            raise HTTPException(409, "Такой логин уже занят")
        user.login = new_login

    if new_email and new_email != user.email:
        if db.query(User).filter(User.email == new_email).first():
            raise HTTPException(409, "Такой email уже занят")
        user.email = new_email

    if new_full_name:
        user.full_name = new_full_name
    if new_phone:
        user.phone = new_phone
    user.company_status = new_company

    db.commit()
    return schemas.UserProfile(
        user_id=user.user_id,
        login=user.login,
        full_name=user.full_name,
        email=user.email,
        phone=user.phone,
        company=user.company_status,
        role=user.role.role_name if user.role else None,
    )


@app.get(
    "/api/me/bookings",
    response_model=schemas.BookingListResponse,
    tags=["profile"],
    summary="Мои бронирования",
)
def api_me_bookings(user=Depends(current_user), db: Session = Depends(get_db)):
    if not user:
        raise HTTPException(401)
    bookings = db.query(Booking).filter(Booking.client_id == user.user_id).order_by(
        Booking.start_time.desc()
    ).all()
    cancelled = db.query(BookingStatus).filter_by(status_name="Отменена").first()
    return schemas.BookingListResponse(bookings=[
        schemas.BookingItem(
            id=b.booking_id,
            number=b.booking_number,
            space=b.space.space_name if b.space else "",
            start=b.start_time.strftime("%d.%m.%Y %H:%M"),
            end=b.end_time.strftime("%d.%m.%Y %H:%M"),
            total=float(b.total_price),
            status=b.status.status_name if b.status else "",
            active=(b.end_time >= datetime.now()) and (b.status_id != cancelled.status_id if cancelled else True),
        )
        for b in bookings
    ])
    

@app.get(
    "/api/me/reviews",
    response_model=schemas.MyReviewListResponse,
    tags=["profile"],
    summary="Мои отзывы",
)
def api_me_reviews(user=Depends(current_user), db: Session = Depends(get_db)):
    if not user:
        raise HTTPException(401)
    reviews = db.query(Review).filter(Review.author_id == user.user_id).all()
    return schemas.MyReviewListResponse(reviews=[
        schemas.MyReviewItem(
            id=r.review_id,
            space=db.get(Space, r.space_id).space_name if db.get(Space, r.space_id) else "",
            rating=r.rating,
            comment=r.comment,
            date=r.published_at.strftime("%d.%m.%Y") if r.published_at else "",
        )
        for r in reviews
    ])


# АДМИН / МЕНЕДЖЕР

@app.get("/admin", response_class=HTMLResponse, tags=["pages"], summary="Админ-панель")
def admin_page(user=Depends(current_user)):
    if not user or not user.role or user.role.role_name not in ("администратор", "менеджер"):
        raise HTTPException(403)
    return HTMLResponse("<h1>Админ-панель (TODO)</h1>")


@app.get(
    "/api/admin/bookings",
    response_model=schemas.AdminBookingListResponse,
    tags=["admin"],
    summary="Все бронирования (менеджер/админ)",
)
def api_admin_bookings(user=Depends(current_user), db: Session = Depends(get_db)):
    if not user or not user.role or user.role.role_name not in ("администратор", "менеджер"):
        raise HTTPException(403)
    bookings = db.query(Booking).order_by(Booking.start_time.desc()).all()
    return schemas.AdminBookingListResponse(bookings=[
        schemas.AdminBookingItem(
            id=b.booking_id,
            number=b.booking_number,
            client=db.get(User, b.client_id).full_name if db.get(User, b.client_id) else "",
            space=db.get(Space, b.space_id).space_name if db.get(Space, b.space_id) else "",
            start=b.start_time.strftime("%d.%m.%Y %H:%M"),
            end=b.end_time.strftime("%d.%m.%Y %H:%M"),
            total=float(b.total_price),
            status=db.get(BookingStatus, b.status_id).status_name if db.get(BookingStatus, b.status_id) else "",
        )
        for b in bookings
    ])


@app.post(
    "/api/admin/confirm/{booking_id}",
    response_model=schemas.OkResponse,
    tags=["admin"],
    summary="Подтвердить бронь",
)
def api_admin_confirm(booking_id: int, user=Depends(current_user), db: Session = Depends(get_db)):
    if not user or not user.role or user.role.role_name not in ("администратор", "менеджер"):
        raise HTTPException(403)
    b = db.get(Booking, booking_id)
    if not b:
        raise HTTPException(404)
    status = db.query(BookingStatus).filter_by(status_name="Подтверждена").first()
    b.status_id = status.status_id
    b.confirmed_by_id = user.user_id
    db.commit()
    return schemas.OkResponse(ok=True)

# НОВЫЕ СТРАНИЦЫ (макеты) 

@app.get("/space/{space_id}/book", response_class=HTMLResponse, tags=["pages"], summary="Выбор даты и времени")
def space_book_page(space_id: int, request: Request, user=Depends(current_user), db: Session = Depends(get_db)):
    if not user:
        return RedirectResponse("/login")
    space = db.get(Space, space_id)
    if not space:
        raise HTTPException(404, "Помещение не найдено")
    return templates.TemplateResponse(request, "book.html", {"user": user, "space_id": space_id})


@app.get("/cart", response_class=HTMLResponse, tags=["pages"], summary="Корзина бронирования")
def cart_page(request: Request, user=Depends(current_user)):
    if not user:
        return RedirectResponse("/login")
    return templates.TemplateResponse(request, "cart.html", {"user": user})


@app.get("/booking/success", response_class=HTMLResponse, tags=["pages"], summary="Бронь оформлена")
def booking_success_page(request: Request, user=Depends(current_user)):
    if not user:
        return RedirectResponse("/login")
    return templates.TemplateResponse(request, "success.html", {"user": user})


@app.get("/my-bookings", response_class=HTMLResponse, tags=["pages"], summary="Мои бронирования")
def my_bookings_page(request: Request, user=Depends(current_user)):
    if not user:
        return RedirectResponse("/login")
    return templates.TemplateResponse(request, "my_bookings.html", {"user": user})


#СЛОТЫ НА ДАТУ 

@app.get(
    "/api/space/{space_id}/slots",
    tags=["spaces"],
    summary="Занятые слоты на дату",
    description="Возвращает список занятых интервалов и рабочие часы (09:00–21:00) для выбранной даты.",
)
def api_space_slots(space_id: int, date: str, db: Session = Depends(get_db)):
    from datetime import date as date_cls, time as time_cls
    try:
        d = date_cls.fromisoformat(date)
    except ValueError:
        raise HTTPException(400, "Неверный формат даты (YYYY-MM-DD)")
    space = db.get(Space, space_id)
    if not space:
        raise HTTPException(404, "Помещение не найдено")

    day_start = datetime.combine(d, time_cls(9, 0))
    day_end = datetime.combine(d, time_cls(21, 0))
    cancelled = db.query(BookingStatus).filter_by(status_name="Отменена").first()
    bookings = db.query(Booking).filter(
        Booking.space_id == space_id,
        Booking.end_time >= day_start,
        Booking.start_time <= day_end,
    )
    if cancelled:
        bookings = bookings.filter(Booking.status_id != cancelled.status_id)

    busy = [
        {"start": b.start_time.isoformat(), "end": b.end_time.isoformat()}
        for b in bookings.all()
    ]
    return {
        "date": d.isoformat(),
        "work_start": "09:00",
        "work_end": "21:00",
        "busy": busy,
    }




if __name__ == "__main__":
    import uvicorn
    uvicorn.run("server:app", host="127.0.0.1", port=8000, reload=True)
