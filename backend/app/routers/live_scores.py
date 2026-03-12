"""
Live skóre z iFortuna (Playwright scraper) – čtení a zápis.
Overlay volá GET /api/live/scores?ticket_ids=... pro zobrazení skóre a času zápasu.
"""
from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import LiveScore, Ticket
from app.schemas import LiveScoreOut, LiveScoreUpsert

router = APIRouter(prefix="/api", tags=["Live scores"])


@router.get("/live/scores", response_model=List[LiveScoreOut])
def get_live_scores(
    ticket_ids: Optional[str] = Query(None, description="Čárkou oddělená ID tiketů (např. 1,2,3)"),
    db: Session = Depends(get_db),
):
    """Vrátí live skóre pro zadané tikety. Pro overlay: ticket_ids z aktivních tiketů."""
    if not ticket_ids or not ticket_ids.strip():
        return []
    ids = [int(x.strip()) for x in ticket_ids.split(",") if x.strip().isdigit()]
    if not ids:
        return []
    scores = (
        db.query(LiveScore)
        .filter(LiveScore.ticket_id.in_(ids))
        .all()
    )
    return [LiveScoreOut(
        ticket_id=s.ticket_id,
        score_home=s.score_home,
        score_away=s.score_away,
        match_time=s.match_time,
        last_updated=s.last_updated,
    ) for s in scores]


@router.put("/live/scores", response_model=LiveScoreOut)
def upsert_live_score(
    payload: LiveScoreUpsert,
    db: Session = Depends(get_db),
):
    """Uloží nebo aktualizuje live skóre pro tiket (volá Playwright scraper)."""
    existing = db.query(LiveScore).filter(LiveScore.ticket_id == payload.ticket_id).first()
    if existing:
        if payload.score_home is not None:
            existing.score_home = payload.score_home
        if payload.score_away is not None:
            existing.score_away = payload.score_away
        if payload.match_time is not None:
            existing.match_time = payload.match_time
        if payload.raw_text is not None:
            existing.raw_text = payload.raw_text
        existing.last_updated = datetime.utcnow()
        db.commit()
        db.refresh(existing)
        return LiveScoreOut(
            ticket_id=existing.ticket_id,
            score_home=existing.score_home,
            score_away=existing.score_away,
            match_time=existing.match_time,
            last_updated=existing.last_updated,
        )
    ticket = db.query(Ticket).filter(Ticket.id == payload.ticket_id).first()
    if not ticket:
        raise HTTPException(status_code=404, detail="Tiket nenalezen")
    new_score = LiveScore(
        ticket_id=payload.ticket_id,
        score_home=payload.score_home,
        score_away=payload.score_away,
        match_time=payload.match_time,
        raw_text=payload.raw_text,
    )
    db.add(new_score)
    db.commit()
    db.refresh(new_score)
    return LiveScoreOut(
        ticket_id=new_score.ticket_id,
        score_home=new_score.score_home,
        score_away=new_score.score_away,
        match_time=new_score.match_time,
        last_updated=new_score.last_updated,
    )
