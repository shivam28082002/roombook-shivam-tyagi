from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Room
from ..schemas import RoomIn, RoomOut, SuggestIn, SuggestOut
from ..scheduling import suggest_slots_for_room

router = APIRouter(prefix="/rooms", tags=["rooms"])


@router.get("", response_model=list[RoomOut])
def list_rooms(db: Session = Depends(get_db)):
    return db.scalars(select(Room).order_by(Room.id)).all()


@router.get("/{room_id}", response_model=RoomOut)
def get_room(room_id: int, db: Session = Depends(get_db)):
    room = db.get(Room, room_id)
    if room is None:
        raise HTTPException(status_code=404, detail="Room not found")
    return room


@router.post("", response_model=RoomOut, status_code=201)
def create_room(payload: RoomIn, db: Session = Depends(get_db)):
    room = Room(name=payload.name, capacity=payload.capacity)
    db.add(room)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="A room with that name already exists")
    return room


@router.get("/{room_id}/suggest", response_model=SuggestOut)
def suggest_slots(
    room_id: int,
    date: str = Query(..., description="Date in YYYY-MM-DD format"),
    duration_min: int = Query(..., gt=0, le=480, description="Meeting duration in minutes"),
    creator_id: int = Query(..., description="Creator user ID"),
    attendee_ids: list[int] = Query(default=[], description="List of attendee user IDs"),
    db: Session = Depends(get_db),
):
    # Validate date format
    try:
        parsed_date = datetime.fromisoformat(date)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid date format. Use YYYY-MM-DD.")

    result = suggest_slots_for_room(
        room_id=room_id,
        date=parsed_date,
        duration_min=duration_min,
        creator_id=creator_id,
        attendee_ids=attendee_ids,
        db=db,
    )

    if result is None:
        raise HTTPException(status_code=404, detail="Room not found")

    return SuggestOut(
        room_id=result["room_id"],
        room_name=result["room_name"],
        date=date,
        slots=result["slots"],
    )
