from datetime import datetime
from pydantic import BaseModel, EmailStr, Field, ConfigDict

class RegisterIn(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=8)

class LoginIn(BaseModel):
    email: EmailStr
    password: str

class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: EmailStr
    full_name: str
    role: str

class EventIn(BaseModel):
    code: str = Field(min_length=2, max_length=40)
    name: str = Field(min_length=2, max_length=160)
    venue: str
    category: str
    starts_at: datetime
    ticket_price: float = Field(ge=0)
    seats_available: int = Field(ge=0)

class EventOut(EventIn):
    model_config = ConfigDict(from_attributes=True)
    id: int

class BookingIn(BaseModel):
    tickets: int = Field(ge=1)

class SeatsIn(BaseModel):
    seats: int = Field(ge=1)

class BookingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    user_id: int
    event_id: int
    tickets: int
    total_price: float
    booked_at: datetime
    status: str
