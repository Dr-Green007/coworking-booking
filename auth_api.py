# отвечает за основную логику токена
from fastapi import FastAPI, HTTPException, Header
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from datetime import datetime, timedelta
import secrets
import hashlib

from pwdlib import PasswordHash

from db import engine, User, Role, AuthToken


app = FastAPI()

password_hasher = PasswordHash.recommended()
def hash_token(token):
    return hashlib.sha256(token.encode()).hexdigest()


def create_token(db, user_id):
    token = secrets.token_urlsafe(32)
    token_record = AuthToken(
        user_id=user_id,
        token_hash=hash_token(token),
        expires_at=datetime.utcnow() + timedelta(days=30),
        revoked=False
    )

    db.add(token_record)
    db.commit()
    return token


def get_current_user(db, authorization):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Токен отсутствует")

    token = authorization.replace("Bearer ", "", 1)

    token_record = db.query(AuthToken).filter_by(
        token_hash=hash_token(token),
        revoked=False
    ).first()

    if not token_record:
        raise HTTPException(401, "Недействительный токен")

    if token_record.expires_at <= datetime.utcnow():
        raise HTTPException(401, "Срок действия токена истёк")

    user = db.query(User).filter_by(
        user_id=token_record.user_id
    ).first()

    if not user:
        raise HTTPException(401, "Пользователь не найден")

    return user, token_record
class RegisterData(BaseModel):
    login: str = Field(min_length=3, max_length=50)
    email: str
    password: str = Field(min_length=8)
    full_name: str


class LoginData(BaseModel):
    login: str
    password: str
@app.post("/register")
def register(data: RegisterData):

    with Session(engine) as db:
        existing_user = db.query(User).filter(
            (User.login == data.login) |
            (User.email == data.email)
        ).first()

        if existing_user:
            raise HTTPException(
                409,
                "Такой логин или email уже зарегистрирован"
            )

        role = db.query(Role).filter_by(
            role_name="client"
        ).first()

        if not role:
            raise HTTPException(500, "Роль client не найдена")
        user = User(
            login=data.login,
            email=data.email,
            password_hash=password_hasher.hash(data.password),
            full_name=data.full_name,
            role_id=role.role_id
        )

        db.add(user)
        db.flush()
        token = create_token(db, user.user_id)

        return {
            "message": "Регистрация успешна",
            "access_token": token,
            "user_id": user.user_id,
            "login": user.login
        }
@app.post("/login")
def login(data: LoginData):

    with Session(engine) as db:

        user = db.query(User).filter_by(
            login=data.login
        ).first()

        if not user:
            raise HTTPException(401, "Неверный логин или пароль")
        if not password_hasher.verify(
            data.password,
            user.password_hash
        ):
            raise HTTPException(401, "Неверный логин или пароль")
        token = create_token(db, user.user_id)

        return {
            "message": "Вход выполнен",
            "access_token": token,
            "user_id": user.user_id,
            "login": user.login
        }
@app.get("/me")
def me(authorization: str = Header(default=None)):

    with Session(engine) as db:

        user, token_record = get_current_user(
            db,
            authorization
        )
        return {
            "user_id": user.user_id,
            "login": user.login,
            "full_name": user.full_name
        }
@app.post("/logout")
def logout(authorization: str = Header(default=None)):

    with Session(engine) as db:

        user, token_record = get_current_user(
            db,
            authorization
        )

        token_record.revoked = True
        db.commit()

        return {
            "message": "Вы вышли из аккаунта"
        }
@app.get("/health")
def health():
    return {"status": "ok"}
