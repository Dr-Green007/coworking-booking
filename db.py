# работа бд
from datetime import datetime
from pathlib import Path
from sqlalchemy import *
from sqlalchemy.orm import *
engine = create_engine(
    f"sqlite:///{(Path(__file__).resolve().parent / 'coworking.db').as_posix()}" # в один момент оно почему то не стало добавлять записи в одной папке, а в предыдущей, поэтому добавил чтобы точно внутри проекта создавалась
)
class Base(DeclarativeBase):pass

# работа с таблицей пользователей
class Role(Base):
    __tablename__ = "Roles"
    role_id = Column(Integer,primary_key=True,autoincrement=True)
    role_name = Column(Text,nullable=False,unique=True)
class User(Base):
    __tablename__ = "Users"
    user_id = Column(Integer,primary_key=True,autoincrement=True)
    role_id = Column(Integer,ForeignKey("Roles.role_id"))
    login = Column(Text,nullable=False,unique=True)
    email = Column(Text,nullable=False,unique=True)
    password_hash = Column(Text,nullable=False)
    full_name = Column(Text,nullable=False)
    phone = Column(Text,nullable=False)
    registered_at = Column(DateTime,default=datetime.now)
    company_status = Column(Text,nullable=True)
    role = relationship("Role")
    is_active = Column(Boolean, default=True, nullable=False)
class Booking(Base):
    __tablename__ = "Booking"
    booking_id = Column(Integer,primary_key=True,autoincrement=True)
    booking_number = Column(Text,nullable=False,unique=True)
    client_id = Column(Integer,ForeignKey("Users.user_id"))
    space_id = Column(Integer,ForeignKey("CoworkingSpaces.space_id"))
    tariff_id = Column(Integer,ForeignKey("Tariff.tariff_id"))
    status_id = Column(Integer,ForeignKey("BookingStatus.status_id"))
    confirmed_by_id = Column(Integer,ForeignKey("Users.user_id"),nullable=True)
    booking_date = Column(DateTime,default=datetime.now)
    start_time = Column(DateTime,nullable=False)
    end_time = Column(DateTime,nullable=False)
    duration = Column(Numeric(10,2),nullable=False)
    total_price = Column(Numeric(12, 2), nullable=False, default=0)
    space = relationship("Space")
    status = relationship("BookingStatus")
    client = relationship("User", foreign_keys=[client_id])
class Review(Base):
    __tablename__ = "Review"
    review_id = Column(Integer,primary_key=True,autoincrement=True)
    space_id = Column(Integer,ForeignKey("CoworkingSpaces.space_id"))
    author_id = Column(Integer,ForeignKey("Users.user_id"))
    booking_id = Column(Integer,ForeignKey("Booking.booking_id"))
    rating = Column(Integer,nullable=False)
    comment = Column(Text,nullable=True)
    published_at = Column(DateTime,default=datetime.now)
    space = relationship("Space")
    author = relationship("User", foreign_keys=[author_id])
class Tariff(Base):
    __tablename__ = "Tariff"
    tariff_id = Column(Integer,primary_key=True,autoincrement=True)
    tariff_name = Column(Text,nullable=False)
    rate = Column(Numeric(10,2),nullable=False)
    billing_name = Column(Text,nullable=False)
class Location(Base):
    __tablename__ = "Locations"
    location_id = Column(Integer,primary_key=True,autoincrement=True)
    location_name = Column(Text,nullable=False)
    address = Column(Text,nullable=False)
    metro_distinct = Column(Text,nullable=True)
class SpaceType(Base):
    __tablename__ = "SpaceTypes"
    space_type_id = Column(Integer,primary_key=True,autoincrement=True)
    type_name = Column(Text,nullable=False,unique=True)
class Space(Base):
    __tablename__ = "CoworkingSpaces"
    space_id = Column(Integer,primary_key=True,autoincrement=True)
    location_id = Column(Integer,ForeignKey("Locations.location_id"))
    space_type_id = Column(Integer,ForeignKey("SpaceTypes.space_type_id"))
    tariff_id = Column(Integer,ForeignKey("Tariff.tariff_id"))
    space_name = Column(Text,nullable=False)
    floor_zone = Column(Text,nullable=False)
    capacity = Column(Integer,nullable=False)
    description = Column(Text,nullable=True)
    photo_url = Column(Text,nullable=True)
    location = relationship("Location")
    space_type = relationship("SpaceType")
    tariff = relationship("Tariff")
    amenities = relationship("Amenity", secondary="SpaceAmenities")
class BookingStatus(Base):
    __tablename__ = "BookingStatus"
    status_id = Column(Integer,primary_key=True,autoincrement=True)
    status_name = Column(Text,nullable=False,unique=True)
class FavoriteSpace(Base):
    __tablename__ = "FavoriteSpaces"
    user_id = Column(Integer,ForeignKey("Users.user_id"),primary_key=True)
    space_id = Column(Integer,ForeignKey("CoworkingSpaces.space_id"),primary_key=True)
class Amenity(Base):
    __tablename__ = "Amenities"
    amenity_id = Column(Integer,primary_key=True,autoincrement=True)
    amenity_name = Column(Text,nullable=False,unique=True)
class SpaceAmenity(Base):
    __tablename__ = "SpaceAmenities"
    space_id = Column(Integer,ForeignKey("CoworkingSpaces.space_id"),primary_key=True)
    amenity_id = Column(Integer,ForeignKey("Amenities.amenity_id"),primary_key=True)
class AuthToken(Base):
    __tablename__ = "AuthTokens"
    token_id = Column(Integer,primary_key=True,autoincrement=True)
    user_id = Column(Integer,ForeignKey("Users.user_id"))
    token = Column(Text,nullable=False,unique=True)
    created_at = Column(DateTime,default=datetime.now)
    expires_at = Column(DateTime,nullable=False)
Base.metadata.create_all(bind=engine)

with engine.begin() as connection:
    user_columns = {
        row[1]
        for row in connection.exec_driver_sql('PRAGMA table_info("Users")')
    }
    if "is_active" not in user_columns:
        connection.exec_driver_sql(
            'ALTER TABLE "Users" '
            'ADD COLUMN "is_active" BOOLEAN NOT NULL DEFAULT 1'
        )

with Session(autoflush=True,bind=engine) as db:
    for role_name in ("admin", "user"):
        role = db.query(Role).filter_by(role_name=role_name).first()
        if role is None:
            db.add(Role(role_name=role_name))
    db.commit()

if __name__ == "__main__":
    with Session(autoflush=True,bind=engine) as db:
        result = db.query(Role).all()
        for role in result:
            print(role.role_id,role.role_name)