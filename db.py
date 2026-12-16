# работа бд
import pandas as pd
from sqlalchemy import *
from sqlalchemy.orm import *
engine = create_engine("sqlite:///coworking.db")
class Base(DeclarativeBase):pass

class Product(Base):
    __tablename__ = "Coworking"
    # здесь пока пусто!