"""
Live skóre z iFortuna.cz – Playwright scraper.
Otevře stránku live-score, najde zápas podle názvů týmů a přečte skóre a čas zápasu.
"""
import asyncio
import logging
import re
import unicodedata
from typing import Optional

from playwright.async_api import async_playwright, Page, TimeoutError as PlaywrightTimeout

logger = logging.getLogger(__name__)

IFORTUNA_LIVE_URL = "https://www.ifortuna.cz/sazeni/live-score"
PAGE_LOAD_TIMEOUT_MS = 25_000
MATCH_FIND_TIMEOUT_MS = 10_000


def _normalize(s: str) -> str:
    """Pro porovnání názvů: lowercase, bez diakritiky, zjednodušené mezery."""
    if not s:
        return ""
    n = unicodedata.normalize("NFKD", (s or "").strip().lower())
    n = "".join(c for c in n if unicodedata.category(c) != "Mn")
    n = re.sub(r"[\-–—:\s]+", " ", n)
    return " ".join(n.split())


def _team_in_text(text: str, team: str) -> bool:
    """Zda normalizovaný název týmu je obsažen v textu (nebo hlavní slova)."""
    if not team or not text:
        return False
    tn = _normalize(team)
    tx = _normalize(text)
    if tn in tx:
        return True
    words = [w for w in tn.split() if len(w) >= 2 and not w.isdigit()]
    return any(w in tx for w in words) if words else False


def _parse_score_from_text(text: str) -> tuple[Optional[int], Optional[int]]:
    """Z textu vytáhne skóre ve tvaru X : Y nebo X:Y."""
    if not text:
        return None, None
    m = re.search(r"(\d+)\s*:\s*(\d+)", text)
    if m:
        return int(m.group(1)), int(m.group(2))
    return None, None


def _parse_match_time_from_text(text: str) -> Optional[str]:
    """Z textu vytáhne čas zápasu: 67', 2. poločas, Poločas, HT, atd."""
    if not text:
        return None
    text = text.strip()
    m = re.search(r"(\d+)\s*['´′]|(\d+)\s*min", text, re.IGNORECASE)
    if m:
        return (m.group(1) or m.group(2) or "") + "'"
    for phrase in [r"2\.\s*poločas", r"2\. poločas", "druhý poločas", "poločas", "HT", r"1\. poločas"]:
        mo = re.search(phrase, text, re.IGNORECASE)
        if mo:
            return mo.group(0).strip()
    return None


async def _scrape_live_score_from_page(
    page: Page,
    home_team: str,
    away_team: str,
) -> dict:
    """
    Na aktuální stránce (live-score) najde zápas podle týmů a vrátí skóre + čas.
    Vrací dict: score_home, score_away, match_time, raw_text, error.
    """
    result = {
        "score_home": None,
        "score_away": None,
        "match_time": None,
        "raw_text": None,
        "error": None,
    }
    try:
        await page.wait_for_load_state("networkidle", timeout=PAGE_LOAD_TIMEOUT_MS)
    except PlaywrightTimeout:
        result["error"] = "Timeout při načítání stránky"
        return result

    try:
        body_text = await page.evaluate("() => document.body.innerText")
        result["raw_text"] = (body_text or "")[:2000]

        # Hledáme blok obsahující oba týmy
        home_n = _normalize(home_team)
        away_n = _normalize(away_team)
        if not home_n and not away_n:
            result["error"] = "Chybí názvy týmů"
            return result

        # Zkusíme najít skóre v celém textu (pokud jsou týmy na stránce)
        if _team_in_text(body_text, home_team) and _team_in_text(body_text, away_team):
            sh, sa = _parse_score_from_text(body_text)
            if sh is not None and sa is not None:
                result["score_home"] = sh
                result["score_away"] = sa
            mt = _parse_match_time_from_text(body_text)
            if mt:
                result["match_time"] = mt

        # Doplněk: hledat element obsahující skóre v blízkosti názvů týmů
        try:
            search_team = (home_team or "")[:50] if (home_team or "") else ""
            if search_team:
                loc = page.get_by_text(search_team, exact=False).first
                if await loc.count() > 0:
                    parent = loc.locator("xpath=ancestor::*[position()<=5]").first
                    if await parent.count() > 0:
                        block = await parent.text_content()
                        if block:
                            sh, sa = _parse_score_from_text(block)
                            if sh is not None and sa is not None:
                                result["score_home"] = sh
                                result["score_away"] = sa
                            if not result["match_time"]:
                                result["match_time"] = _parse_match_time_from_text(block)
        except Exception:
            pass

        if result["score_home"] is None and result["score_away"] is None and not result["error"]:
            result["error"] = "Skóre na stránce nenalezeno (zkontrolujte selektory)"
    except Exception as e:
        logger.exception("ifortuna_live_scraper: chyba při čtení stránky")
        result["error"] = str(e)
    return result


async def scrape_ifortuna_live(
    home_team: str,
    away_team: str,
    headless: bool = True,
) -> dict:
    """
    Spustí headless prohlížeč, otevře iFortuna live-score a vrátí skóre + čas zápasu.
    Vrací dict: score_home, score_away, match_time, raw_text, error.
    """
    if not home_team and not away_team:
        return {"score_home": None, "score_away": None, "match_time": None, "raw_text": None, "error": "Chybí týmy"}

    result = {
        "score_home": None,
        "score_away": None,
        "match_time": None,
        "raw_text": None,
        "error": None,
    }
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=headless)
        try:
            context = await browser.new_context(
                viewport={"width": 1280, "height": 720},
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            )
            page = await context.new_page()
            await page.goto(IFORTUNA_LIVE_URL, wait_until="domcontentloaded", timeout=PAGE_LOAD_TIMEOUT_MS)
            result = await _scrape_live_score_from_page(page, home_team or "", away_team or "")
        except Exception as e:
            logger.exception("ifortuna_live_scraper: playwright chyba")
            result["error"] = str(e)
        finally:
            await browser.close()
    return result


def run_scrape_ifortuna_live(home_team: str, away_team: str, headless: bool = True) -> dict:
    """Synchronní obal pro asyncio – volání z plánovače nebo API."""
    return asyncio.run(scrape_ifortuna_live(home_team, away_team, headless=headless))
