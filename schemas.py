# Pydantic-схемы для документации API (Swagger/OpenAPI)
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


#AUTH 
class AuthResponse(BaseModel):
    user_id: int
    login: str
    full_name: str
    role: Optional[str] = None
    message: str = "OK"


#CATALOG 
class SpaceCard(BaseModel):
    space_id: int
    name: str
    type: Optional[str] = None
    location: Optional[str] = None
    capacity: int
    photo: Optional[str] = None
    tariff_name: Optional[str] = None
    rate: Optional[float] = None
    billing: Optional[str] = None
    avg_rating: Optional[float] = None


class SpaceListResponse(BaseModel):
    spaces: list[SpaceCard]


# SPACE DETAIL
class TariffInfo(BaseModel):
    name: str
    rate: float
    billing: str


class ReviewItem(BaseModel):
    id: int
    author: str
    rating: int
    comment: Optional[str] = None
    date: str


class BusyInterval(BaseModel):
    start: str
    end: str


class SpaceDetailResponse(BaseModel):
    space_id: int
    name: str
    description: Optional[str] = None
    photo: Optional[str] = None
    floor: str
    capacity: int
    location: str
    address: str
    metro: Optional[str] = None
    tariff: TariffInfo
    amenities: list[str]
    reviews: list[ReviewItem]
    avg_rating: Optional[float] = None
    busy: list[BusyInterval]


# BOOKINGS
class BookingCreate(BaseModel):
    space_id: int = Field(..., description="ID рабочего места")
    start: datetime = Field(..., description="Начало брони (ISO)")
    end: datetime = Field(..., description="Окончание брони (ISO)")


class BookingCreateResponse(BaseModel):
    booking_number: str
    total: float
    id: int


class BookingItem(BaseModel):
    id: int
    number: str
    space: str
    start: str
    end: str
    total: float
    status: str
    active: bool


class BookingListResponse(BaseModel):
    bookings: list[BookingItem]


class CancelResponse(BaseModel):
    ok: bool
    message: str = "Бронь отменена"


# PROFILE 
class UserProfile(BaseModel):
    user_id: int
    login: str
    full_name: str
    email: str
    phone: str
    company: Optional[str] = None
    role: Optional[str] = None

class MyReviewItem(BaseModel):
    id: int
    space: str
    rating: int
    comment: Optional[str] = None
    date: str


class MyReviewListResponse(BaseModel):
    reviews: list[MyReviewItem]


# ADMIN
class AdminBookingItem(BaseModel):
    id: int
    number: str
    client: str
    space: str
    start: str
    end: str
    total: float
    status: str


class AdminBookingListResponse(BaseModel):
    bookings: list[AdminBookingItem]


class OkResponse(BaseModel):
    ok: bool