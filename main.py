from datetime import datetime, timezone
from fastapi import FastAPI, Depends, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from sqlalchemy import select
from .database import Base, engine, get_db
from .models import User, Event, Booking, BookingStatus
from .schemas import RegisterIn, LoginIn, UserOut, EventIn, EventOut, BookingIn, BookingOut, SeatsIn
from .security import hash_password, verify_password, create_access_token
from .dependencies import current_user, admin_user

Base.metadata.create_all(bind=engine)
app = FastAPI(title="Event Ticket Booking API", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

def now_utc():
    return datetime.now(timezone.utc)

def as_utc(value):
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)

@app.get("/api/health")
def health():
    return {"status": "ok"}

@app.post("/api/auth/register", response_model=UserOut, status_code=201)
def register(data: RegisterIn, db: Session = Depends(get_db)):
    if db.scalar(select(User).where(User.email == data.email)):
        raise HTTPException(409, "Email is already registered")
    user = User(email=data.email, full_name=data.full_name, password_hash=hash_password(data.password))
    db.add(user); db.commit(); db.refresh(user)
    return user

@app.post("/api/auth/login")
def login(data: LoginIn, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == data.email))
    if not user or not verify_password(data.password, user.password_hash):
        raise HTTPException(401, "Invalid email or password")
    return {"access_token": create_access_token(user.id), "token_type": "bearer", "user": UserOut.model_validate(user)}

@app.get("/api/events", response_model=list[EventOut])
def list_events(db: Session = Depends(get_db)):
    return db.scalars(select(Event).where(Event.starts_at > now_utc()).order_by(Event.starts_at)).all()

@app.get("/api/events/search", response_model=list[EventOut])
def search_events(name: str | None = None, venue: str | None = None, category: str | None = None,
                  from_date: datetime | None = None, to_date: datetime | None = None,
                  min_price: float | None = Query(None, ge=0), max_price: float | None = Query(None, ge=0),
                  db: Session = Depends(get_db)):
    stmt = select(Event).where(Event.starts_at > now_utc())
    if name: stmt = stmt.where(Event.name.ilike(f"%{name}%"))
    if venue: stmt = stmt.where(Event.venue.ilike(f"%{venue}%"))
    if category: stmt = stmt.where(Event.category.ilike(f"%{category}%"))
    if from_date: stmt = stmt.where(Event.starts_at >= from_date)
    if to_date: stmt = stmt.where(Event.starts_at <= to_date)
    if min_price is not None: stmt = stmt.where(Event.ticket_price >= min_price)
    if max_price is not None: stmt = stmt.where(Event.ticket_price <= max_price)
    return db.scalars(stmt.order_by(Event.starts_at)).all()

@app.post("/api/events", response_model=EventOut, status_code=201)
def create_event(data: EventIn, db: Session = Depends(get_db), _: User = Depends(admin_user)):
    if db.scalar(select(Event).where(Event.code == data.code)):
        raise HTTPException(409, "Event code already exists")
    event = Event(**data.model_dump())
    db.add(event); db.commit(); db.refresh(event)
    return event

@app.put("/api/events/{event_id}", response_model=EventOut)
def update_event(event_id: int, data: EventIn, db: Session = Depends(get_db), _: User = Depends(admin_user)):
    event = db.get(Event, event_id)
    if not event: raise HTTPException(404, "Event not found")
    duplicate = db.scalar(select(Event).where(Event.code == data.code, Event.id != event_id))
    if duplicate: raise HTTPException(409, "Event code already exists")
    for key, value in data.model_dump().items(): setattr(event, key, value)
    db.commit(); db.refresh(event)
    return event

@app.delete("/api/events/{event_id}", status_code=204)
def delete_event(event_id: int, db: Session = Depends(get_db), _: User = Depends(admin_user)):
    event = db.get(Event, event_id)
    if not event: raise HTTPException(404, "Event not found")
    if db.scalar(select(Booking).where(Booking.event_id == event_id)):
        raise HTTPException(409, "Cannot delete an event with booking history")
    db.delete(event); db.commit()

@app.post("/api/events/{event_id}/add-seats", response_model=EventOut)
def add_seats(event_id: int, data: SeatsIn, db: Session = Depends(get_db), _: User = Depends(admin_user)):
    event = db.get(Event, event_id)
    if not event: raise HTTPException(404, "Event not found")
    event.seats_available += data.seats
    db.commit(); db.refresh(event)
    return event

@app.post("/api/events/{event_id}/book", response_model=BookingOut, status_code=201)
def book_event(event_id: int, data: BookingIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    # Locking is dialect-dependent; the conditional update prevents overselling under concurrent requests.
    event = db.scalar(select(Event).where(Event.id == event_id))
    if not event: raise HTTPException(404, "Event not found")
    if as_utc(event.starts_at) <= now_utc(): raise HTTPException(400, "This event has already started")
    if data.tickets > event.seats_available: raise HTTPException(400, "Not enough seats available")
    from sqlalchemy import update
    result = db.execute(update(Event).where(Event.id == event_id, Event.seats_available >= data.tickets,
        Event.starts_at > now_utc()).values(seats_available=Event.seats_available-data.tickets))
    if result.rowcount != 1:
        db.rollback()
        raise HTTPException(409, "Seats are no longer available; refresh and try again")
    booking = Booking(user_id=user.id, event_id=event_id, tickets=data.tickets,
                      total_price=round(event.ticket_price * data.tickets, 2), status=BookingStatus.confirmed)
    db.add(booking); db.commit(); db.refresh(booking)
    return booking

@app.get("/api/bookings/me", response_model=list[BookingOut])
def my_bookings(db: Session = Depends(get_db), user: User = Depends(current_user)):
    return db.scalars(select(Booking).where(Booking.user_id == user.id).order_by(Booking.booked_at.desc())).all()

@app.post("/api/bookings/{booking_id}/cancel", response_model=BookingOut)
def cancel_booking(booking_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    booking = db.get(Booking, booking_id)
    if not booking: raise HTTPException(404, "Booking not found")
    if booking.user_id != user.id: raise HTTPException(403, "You can only cancel your own bookings")
    if booking.status == BookingStatus.cancelled: raise HTTPException(409, "Booking is already cancelled")
    event = db.get(Event, booking.event_id)
    if as_utc(event.starts_at) <= now_utc(): raise HTTPException(400, "Cancellation is allowed only before the event starts")
    event.seats_available += booking.tickets
    booking.status = BookingStatus.cancelled
    db.commit(); db.refresh(booking)
    return booking
