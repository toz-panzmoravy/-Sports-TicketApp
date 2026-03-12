"""
Diagnostický endpoint pro ladění importu ze sázkových kanceláří do overlay.

Overlay načítá tikety z GET /api/tickets?active_or_live=1. Tento endpoint vrací
stejná data + souhrn a kontrolní seznam, abyste rychle zjistili, proč se tikety
nezobrazují nebo jsou ve špatné sekci (Právě hraje vs Vsazené).
"""
from collections import defaultdict

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models import LiveScore, Ticket, TicketStatus
from app.services.live_score_scheduler import get_live_window_ticket_count, get_scheduler_status

router = APIRouter(prefix="/api/debug", tags=["Debug – import a overlay"])


@router.get("/overlay-feed")
def debug_overlay_feed(db: Session = Depends(get_db)):
    """
    Vrací to, co overlay skutečně dostane (status=open), plus diagnostiku.

    Použití: otevřete v prohlížeči http://localhost:15555/api/debug/overlay-feed
    po spuštění backendu. Zkontrolujte:
    - total: má být > 0 po importu z extension
    - by_bookmaker: Tipsport/Betano/Fortuna musí mít správné názvy (overlay filtruje podle bookmaker.name)
    - is_live_count: tikety označené jako Live
    - without_event_date: tikety bez data výkopu (overlay je může schovat nebo dát do „other“)
    - sample: ukázka prvních 5 tiketů – ověřte bookmaker_name, event_date, is_live
    """
    # Stejný dotaz jako overlay: jen nevyhodnocené (status=open)
    query = (
        db.query(Ticket)
        .options(
            joinedload(Ticket.bookmaker),
            joinedload(Ticket.sport),
            joinedload(Ticket.league),
        )
        .filter(Ticket.status == TicketStatus.open)
    )
    tickets = query.order_by(Ticket.event_date.asc().nulls_last(), Ticket.id.asc()).limit(500).all()

    by_bookmaker = defaultdict(int)
    is_live_count = 0
    without_event_date = 0
    roots_only = [t for t in tickets if t.parent_id is None]

    for t in tickets:
        name = t.bookmaker.name if t.bookmaker else ""
        if name:
            by_bookmaker[name] += 1
        if t.is_live:
            is_live_count += 1
        if t.event_date is None:
            without_event_date += 1

    sample = []
    for t in tickets[:10]:
        sample.append({
            "id": t.id,
            "parent_id": t.parent_id,
            "home_team": t.home_team,
            "away_team": t.away_team,
            "event_date": t.event_date.isoformat() if t.event_date else None,
            "is_live": bool(t.is_live),
            "bookmaker_name": t.bookmaker.name if t.bookmaker else None,
            "bookmaker_id": t.bookmaker_id,
            "status": t.status.value if hasattr(t.status, "value") else str(t.status),
        })

    # Overlay filtruje podle bookmaker.name – musí být přesně "Tipsport", "Betano", "Fortuna"
    expected_names = {"Tipsport", "Betano", "Fortuna"}
    unknown_bookmakers = [n for n in by_bookmaker if n and n not in expected_names]

    checklist = {
        "api_url": "Overlay volá GET /api/tickets?active_or_live=1&limit=500. Backend musí běžet na http://127.0.0.1:15555 (nebo URL z nastavení overlay).",
        "status_open": "V seznamu jsou jen tikety se status=open. Vyhodnocené (won/lost/void) overlay nezobrazuje.",
        "bookmaker_name": "Každý tiket musí mít bookmaker s name přesně 'Tipsport', 'Betano' nebo 'Fortuna'. Overlay filtruje podle těchto názvů (T/B/F).",
        "event_date": "Pro rozdělení 'Právě hraje' vs 'Vsazené' overlay potřebuje event_date (čas výkopu). Bez něj jde tiket do 'other' nebo jen do jedné sekce.",
        "is_live": "Tikety označené is_live=true jdou do sekce 'Právě hraje'.",
    }

    return {
        "summary": {
            "total": len(tickets),
            "roots_only": len(roots_only),
            "by_bookmaker": dict(by_bookmaker),
            "is_live_count": is_live_count,
            "without_event_date": without_event_date,
        },
        "warnings": [
            w for w in [
                f"Tikety bez bookmaker.name nebo s neznámým názvem: {unknown_bookmakers}"
                if unknown_bookmakers else None,
                f"{without_event_date} tiketů nemá event_date – overlay může zobrazit jen část."
                if without_event_date else None,
            ]
            if w
        ],
        "checklist": checklist,
        "sample": sample,
    }


@router.get("/live-score-status")
def debug_live_score_status(db: Session = Depends(get_db)):
    """
    Diagnostika live skóre: počet záznamů v live_scores, počet tiketů v „live“ okně,
    čas posledního běhu scheduleru a poslední chyba.
    Použití: http://localhost:15555/api/debug/live-score-status
    """
    live_scores_count = db.query(LiveScore).count()
    tickets_in_live_window = get_live_window_ticket_count(db)
    scheduler_status = get_scheduler_status()
    return {
        "live_scores_count": live_scores_count,
        "tickets_in_live_window": tickets_in_live_window,
        "scheduler": scheduler_status,
        "hint": "Pokud tickets_in_live_window > 0 a live_scores_count zůstává 0, zkontrolujte scheduler.last_error a Playwright (install chromium).",
    }
