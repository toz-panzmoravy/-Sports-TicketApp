"""
Plánovač live skóre: projde všechny tikety v aplikaci, sestaví seznam kdy který zápas
začíná (event_date). Každou minutu pouze zkontroluje, jestli už nastal čas nějakého
zápasu – teprve pak pro ten tiket začne stahovat skóre z iFortuna a zapisovat do live_scores.
"""
import logging
from datetime import datetime, timedelta
from typing import Optional

from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import LiveScore, Sport, Ticket, TicketStatus
from app.services.football_data_live import fetch_live_score_football_api, is_football_sport
from app.services.ifortuna_live_scraper import run_scrape_ifortuna_live
from app.services.sofascore_live_scraper import run_scrape_sofascore_live

logger = logging.getLogger(__name__)

# Po začátku zápasu (event_date) stahujeme skóre max. ještě tolik minut
MATCH_LIVE_WINDOW_MIN = 150

_scheduler: Optional[BackgroundScheduler] = None
_last_run_utc: Optional[datetime] = None
_last_error: Optional[str] = None


def get_scheduler_status() -> dict:
    """Stav scheduleru pro diagnostický endpoint (last run, last error)."""
    return {
        "last_run_utc": _last_run_utc.isoformat() if _last_run_utc else None,
        "last_error": _last_error,
    }


def get_live_window_ticket_count(db: Session) -> int:
    """Počet open tiketů s event_date v „live“ okně (event_date <= now <= event_date+150 min)."""
    return len(_get_tickets_in_live_window(db))


def _get_all_tickets_with_start_time(db: Session) -> list:
    """
    Projde všechny tikety v aplikaci a vrátí seznam těch, u kterých je znám čas začátku.
    Vrací list (ticket_id, event_date, home_team, away_team, sport_name).
    """
    rows = (
        db.query(Ticket.id, Ticket.event_date, Ticket.home_team, Ticket.away_team, Sport.name)
        .outerjoin(Sport, Ticket.sport_id == Sport.id)
        .filter(
            Ticket.status == TicketStatus.open,
            Ticket.event_date.isnot(None),
        )
        .all()
    )
    return [
        (r.id, r.event_date, r.home_team or "", r.away_team or "", r.name or "")
        for r in rows
    ]


def _get_tickets_in_live_window(db: Session) -> list:
    """
    Tikety v „live“ okně: open, s event_date, ne AKU,
    event_date <= now <= event_date + MATCH_LIVE_WINDOW_MIN.
    Vrací list (ticket_id, event_date, home_team, away_team, sport_name).
    """
    schedule = _get_all_tickets_with_start_time(db)
    if not schedule:
        return []
    now = datetime.utcnow()
    window_end = timedelta(minutes=MATCH_LIVE_WINDOW_MIN)
    out = []
    for ticket_id, event_date, home_team, away_team, sport_name in schedule:
        if not event_date:
            continue
        if (home_team or "").strip() == "AKU":
            continue
        if now < event_date:
            continue
        if now > event_date + window_end:
            continue
        out.append((ticket_id, event_date, home_team, away_team, sport_name or ""))
    return out


def _upsert_live_score(
    db: Session,
    ticket_id: int,
    score_home: Optional[int],
    score_away: Optional[int],
    match_time: Optional[str],
    raw_text: Optional[str],
) -> None:
    """Uloží nebo aktualizuje záznam v live_scores."""
    row = db.query(LiveScore).filter(LiveScore.ticket_id == ticket_id).first()
    if row:
        if score_home is not None:
            row.score_home = score_home
        if score_away is not None:
            row.score_away = score_away
        if match_time is not None:
            row.match_time = match_time
        if raw_text is not None:
            row.raw_text = raw_text
        row.last_updated = datetime.utcnow()
    else:
        row = LiveScore(
            ticket_id=ticket_id,
            score_home=score_home,
            score_away=score_away,
            match_time=match_time,
            raw_text=raw_text,
        )
        db.add(row)
    db.commit()


def _job_ifortuna_live_scrape() -> None:
    """
    Jedna iterace (každou 1 min):
    1) Projde všechny tikety v aplikaci a sestaví seznam „kdy který zápas začíná“ (event_date).
    2) Pro každý tiket v seznamu zkontroluje: už nastal čas začátku? (event_date <= now <= event_date + okno)
    3) Teprve pro ty, u kterých ano, začne zjišťovat skóre na iFortuna a zapisovat do live_scores.
    """
    global _last_run_utc, _last_error
    _last_run_utc = datetime.utcnow()
    _last_error = None
    db = SessionLocal()
    try:
        in_window = _get_tickets_in_live_window(db)
        logger.info("live_score_scheduler: tikety v live okně: %s", len(in_window))
        if not in_window:
            return
        for ticket_id, event_date, home_team, away_team, sport_name in in_window:
            try:
                # 1) Hlavní zdroj: SofaScore (vyhledání „Domácí - Hosté“, 1. událost, skóre + čas)
                result = run_scrape_sofascore_live(
                    home_team=home_team,
                    away_team=away_team,
                    headless=True,
                )
                if not result.get("error") and (
                    result.get("score_home") is not None or result.get("score_away") is not None
                ):
                    _upsert_live_score(
                        db,
                        ticket_id=ticket_id,
                        score_home=result.get("score_home"),
                        score_away=result.get("score_away"),
                        match_time=result.get("match_time"),
                        raw_text=result.get("raw_text"),
                    )
                    logger.info(
                        "live_score_scheduler: ticket %s skóre %s:%s (SofaScore)",
                        ticket_id,
                        result.get("score_home"),
                        result.get("score_away"),
                    )
                    continue
                # 2) Fallback: fotbal → football-data.org (HTTP, bez browseru)
                if is_football_sport(sport_name):
                    fd_result = fetch_live_score_football_api(home_team, away_team)
                    if fd_result and (
                        fd_result.get("score_home") is not None or fd_result.get("score_away") is not None
                    ):
                        match_time = fd_result.get("scraped_text") or (
                            f"{fd_result['minute']}'" if fd_result.get("minute") is not None else None
                        )
                        _upsert_live_score(
                            db,
                            ticket_id=ticket_id,
                            score_home=fd_result.get("score_home"),
                            score_away=fd_result.get("score_away"),
                            match_time=match_time,
                            raw_text=fd_result.get("scraped_text"),
                        )
                        logger.info(
                            "live_score_scheduler: ticket %s skóre %s:%s (football-data.org)",
                            ticket_id,
                            fd_result.get("score_home"),
                            fd_result.get("score_away"),
                        )
                        continue
                # 3) Fallback: iFortuna (všechny sporty)
                _last_error = result.get("error") if result else None
                result = run_scrape_ifortuna_live(
                    home_team=home_team,
                    away_team=away_team,
                    headless=True,
                )
                if result.get("error"):
                    _last_error = result["error"]
                    logger.warning(
                        "live_score_scheduler: ticket %s – iFortuna: %s",
                        ticket_id,
                        result["error"],
                    )
                    continue
                _upsert_live_score(
                    db,
                    ticket_id=ticket_id,
                    score_home=result.get("score_home"),
                    score_away=result.get("score_away"),
                    match_time=result.get("match_time"),
                    raw_text=result.get("raw_text"),
                )
                logger.info(
                    "live_score_scheduler: ticket %s skóre %s:%s (iFortuna)",
                    ticket_id,
                    result.get("score_home"),
                    result.get("score_away"),
                )
            except Exception as e:
                _last_error = str(e)
                logger.warning("live_score_scheduler: ticket %s: %s", ticket_id, e)
    finally:
        db.close()


def start_live_score_scheduler() -> None:
    """Spustí na pozadí úlohu každou minutu."""
    global _scheduler
    if _scheduler is not None:
        return
    _scheduler = BackgroundScheduler()
    _scheduler.add_job(_job_ifortuna_live_scrape, "interval", minutes=1, id="ifortuna_live")
    _scheduler.start()
    logger.info("Live score scheduler started (interval 1 min)")


def stop_live_score_scheduler() -> None:
    """Zastaví plánovač."""
    global _scheduler
    if _scheduler is None:
        return
    _scheduler.shutdown(wait=False)
    _scheduler = None
    logger.info("Live score scheduler stopped")
