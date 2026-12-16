# работа бд
from datetime import datetime
import pandas as pd
from sqlalchemy import *
from sqlalchemy.orm import *
engine = create_engine("sqlite:///coworking.db")
class Base(DeclarativeBase):pass

# работа с таблицей пользователей
class User(Base):
    __tablename__ = "Users"
    id = Column(Integer,primary_key=True,autoincrement=True)
    login = Column(Text,nullable=False,unique=True)
    email = Column(Text,nullable=False,unique=True)
    password_hash = Column(String(255),nullable=False)
    fio = Column(Text,nullable=False)
    phone = Column(Text,nullable=False)
    role = Column(Text,nullable=False)
    registration_date = Column(DateTime,default=datetime.now())
    company_status = Column(Boolean,default=False)
    favorite_space = relationship("user_favorite_space",back_populates="user_login")

class user_favorite_space(Base):
    __tablename__ = "user_favorite_space"
    user_id = Column(Integer,ForeignKey("Users.id"))
    space_id = Column(Integer,ForeignKey("CoworkingSpaces.id"))
    user = relationship("User",back_populates="favorite_space")
    space = relationship("coworking_space",back_populates="favorited_by")

class coworking_space(Base):
    __tablename__ = "CoworkingSpaces"
    id = Column(Integer,primary_key=True,autoincrement=True)
    favorited_by = relationship("user_favorite_space",back_populates="space")
Base.metadata.create_all(bind=engine)