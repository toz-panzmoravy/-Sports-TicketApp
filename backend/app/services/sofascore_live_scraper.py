"""
Live skóre z SofaScore.com – Playwright scraper.
1) Otevře sofascore.com, do vyhledávání vloží „Domácí - Hosté“.
2) Po zobrazení dropdownu vybere první událost.
3) Na stránce zápasu přečte skóre a čas z bloku s live stavem.
"""
import asyncio
import logging
import re
from typing import Optional

from playwright.async_api import async_playwright, Page, TimeoutError as PlaywrightTimeout

logger = logging.getLogger(__name__)

SOFASCORE_URL = "https://www.sofascore.com/"
PAGE_LOAD_TIMEOUT_MS = 25_000
SEARCH_WAIT_MS = 4_000
DROPDOWN_WAIT_MS = 5_000
MATCH_PAGE_WAIT_MS = 10_000


def _parse_score_from_html_text(text: str) -> tuple[Optional[int], Optional[int]]:
    """Z textu typu '1 - 1' nebo '2 - 0' vytáhne (score_home, score_away)."""
    if not text:
        return None, None
    # SofaScore: "1" - "1" nebo v jednom řádku "1 - 1"
    m = re.search(r"(\d+)\s*[-–—]\s*(\d+)", text.strip())
    if m:
        return int(m.group(1)), int(m.group(2))
    return None, None


def _parse_match_time_from_page(text: str) -> Optional[str]:
    """Čas zápasu ve tvaru 78:33 (minuty:sekundy) nebo 67'."""
    if not text:
        return None
    # MM:SS (live čas na SofaScore)
    m = re.search(r"\b(\d{1,3}):(\d{2})\b", text)
    if m:
        return f"{m.group(1)}:{m.group(2)}"
    # Fallback: 67' style
    m = re.search(r"(\d+)\s*['´′]", text)
    if m:
        return m.group(1) + "'"
    return None


def _parse_score_from_text(text: str) -> tuple[Optional[int], Optional[int]]:
    """Z celého textu stránky najde skóre ve tvaru X - Y nebo X : Y."""
    if not text:
        return None, None
    m = re.search(r"(\d+)\s*[-–—]\s*(\d+)", text)
    if m:
        return int(m.group(1)), int(m.group(2))
    m = re.search(r"(\d+)\s*:\s*(\d+)", text)
    if m:
        return int(m.group(1)), int(m.group(2))
    return None, None


async def _extract_score_and_time_from_match_page(page: Page) -> dict:
    """
    Na aktuální stránce zápasu (SofaScore) najde blok se skóre a časem.
    Struktura: skóre v spanech textStyle_display.extraLarge (X - Y), čas např. 78:33.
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
        await page.wait_for_load_state("domcontentloaded", timeout=MATCH_PAGE_WAIT_MS)
        await page.wait_for_timeout(1500)  # nechat dohnat live blok
    except PlaywrightTimeout:
        result["error"] = "Timeout při načítání stránky zápasu"
        return result

    try:
        # Skóre: blok s " - " mezi čísly (SofaScore používá např. textStyle_display.extraLarge)
        # Možné selektory: [class*="display.extraLarge"], nebo celý body a hledat regex
        body_text = await page.evaluate("() => document.body.innerText")
        result["raw_text"] = (body_text or "")[:3000]

        # Skóre: první výskyt "X - Y" v kontextu (čísla jako skóre)
        sh, sa = _parse_score_from_text(body_text)
        if sh is not None and sa is not None:
            result["score_home"] = sh
            result["score_away"] = sa
        result["match_time"] = _parse_match_time_from_page(body_text)

        # Alternativa: vybrat element obsahující live skóre (class s "live" nebo blok se skóre)
        if result["score_home"] is None and result["score_away"] is None:
            try:
                # SofaScore: blok s třídou obsahující "display" a čísla
                score_el = await page.locator('[class*="display"][class*="extraLarge"]').first
                if await score_el.count() > 0:
                    score_text = await score_el.inner_text()
                    sh, sa = _parse_score_from_html_text(score_text)
                    if sh is not None and sa is not None:
                        result["score_home"] = sh
                        result["score_away"] = sa
            except Exception:
                pass

        if result["score_home"] is None and result["score_away"] is None and not result["error"]:
            result["error"] = "Skóre na stránce SofaScore nenalezeno"
    except Exception as e:
        logger.exception("sofascore_live_scraper: chyba při čtení stránky zápasu")
        result["error"] = str(e)
    return result


async def scrape_sofascore_live(
    home_team: str,
    away_team: str,
    headless: bool = True,
) -> dict:
    """
    1) Otevře SofaScore, do search pole vloží „home_team - away_team“.
    2) Po dropdownu klikne na první událost.
    3) Na stránce zápasu přečte skóre a čas.
    Vrací dict: score_home, score_away, match_time, raw_text, error.
    """
    if not (home_team or away_team):
        return {
            "score_home": None,
            "score_away": None,
            "match_time": None,
            "raw_text": None,
            "error": "Chybí názvy týmů",
        }

    search_query = f"{home_team.strip()} - {away_team.strip()}"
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
                viewport={"width": 1280, "height": 800},
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                locale="en-US",
            )
            page = await context.new_page()
            await page.goto(SOFASCORE_URL, wait_until="domcontentloaded", timeout=PAGE_LOAD_TIMEOUT_MS)
            await page.wait_for_timeout(2000)

            # 1) Najít search pole a vložit dotaz
            search_input = page.get_by_placeholder("Search").or_(page.locator('input[type="search"]')).first
            try:
                await search_input.wait_for(state="visible", timeout=SEARCH_WAIT_MS)
            except PlaywrightTimeout:
                # Zkusit kliknout na ikonu vyhledávání a pak input
                search_btn = page.locator('[aria-label="Search"]').or_(page.get_by_role("search")).first
                if await search_btn.count() > 0:
                    await search_btn.click()
                    await page.wait_for_timeout(500)
                search_input = page.get_by_placeholder("Search").or_(page.locator('input[type="search"]')).first
                await search_input.wait_for(state="visible", timeout=3000)
            await search_input.fill("")
            await search_input.fill(search_query)
            await page.wait_for_timeout(DROPDOWN_WAIT_MS)

            # 2) Dropdown – vybrat první událost (odkaz na zápas)
            # SofaScore výsledky: často odkaz s href obsahujícím /event/ nebo /e/
            first_event = page.locator('a[href*="/event/"]').or_(page.locator('a[href*="/e/"]')).first
            try:
                await first_event.wait_for(state="visible", timeout=5000)
                await first_event.click()
            except PlaywrightTimeout:
                result["error"] = "Dropdown s událostmi se neobjevil nebo je prázdný"
                return result

            # 3) Počkat na načtení stránky zápasu a přečíst skóre a čas
            await page.wait_for_load_state("domcontentloaded", timeout=MATCH_PAGE_WAIT_MS)
            await page.wait_for_timeout(2000)
            result = await _extract_score_and_time_from_match_page(page)

        except Exception as e:
            logger.exception("sofascore_live_scraper: playwright chyba")
            result["error"] = str(e)
        finally:
            await browser.close()

    return result


def run_scrape_sofascore_live(home_team: str, away_team: str, headless: bool = True) -> dict:
    """Synchronní obal pro volání z plánovače."""
    return asyncio.run(scrape_sofascore_live(home_team, away_team, headless=headless))
