"""
Debug script: spustí SofaScore scraper s VIDITELNÝM prohlížečem a zpomalenými kroky.
Uvidíte, co Playwright dělá (otevření stránky, vyhledání pole, kliknutí na výsledek).
Použití (z adresáře backend):
  venv\Scripts\python.exe scripts\debug_sofascore_browser.py
  venv\Scripts\python.exe scripts\debug_sofascore_browser.py --home "Slavia Praha" --away "Sparta Praha"
  venv\Scripts\python.exe scripts\debug_sofascore_browser.py --home "Real Madrid" --away "Barcelona" --pause
"""
import argparse
import asyncio
import re

from playwright.async_api import async_playwright, TimeoutError as PlaywrightTimeout

SOFASCORE_URL = "https://www.sofascore.com/"
# Zpomalení každé akce (ms) – lépe uvidíte, co se děje
SLOW_MO_MS = 600
PAGE_LOAD_TIMEOUT_MS = 30_000
SEARCH_WAIT_MS = 8_000
DROPDOWN_WAIT_MS = 6_000
MATCH_PAGE_WAIT_MS = 12_000


def log(msg: str) -> None:
    print(f"[SofaScore debug] {msg}", flush=True)


async def run(headless: bool, home_team: str, away_team: str, pause_at_end: bool) -> None:
    search_query = f"{home_team.strip()} - {away_team.strip()}"
    log(f"Vyhledávám: '{search_query}'")
    log("Prohlížeč se spouští (headless=False, slow_mo) – měli byste vidět okno Chromia.")
    print(flush=True)

    async with async_playwright() as p:
        # Viditelný prohlížeč + zpomalení akcí
        browser = await p.chromium.launch(headless=headless, slow_mo=SLOW_MO_MS)
        try:
            context = await browser.new_context(
                viewport={"width": 1280, "height": 800},
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                locale="en-US",
            )
            page = await context.new_page()

            log("1/4 Načítám SofaScore...")
            await page.goto(SOFASCORE_URL, wait_until="domcontentloaded", timeout=PAGE_LOAD_TIMEOUT_MS)
            await page.wait_for_timeout(2500)
            log("   Stránka načtena.")

            log("2/4 Hledám vyhledávací pole a píšu dotaz...")
            search_input = page.get_by_placeholder("Search").or_(page.locator('input[type="search"]')).first
            try:
                await search_input.wait_for(state="visible", timeout=SEARCH_WAIT_MS)
                log("   Pole nalezeno (placeholder 'Search' nebo input[type=search]).")
            except PlaywrightTimeout:
                log("   Pole s placeholder 'Search' nebylo nalezeno – zkouším kliknout na ikonu vyhledávání...")
                search_btn = page.locator('[aria-label="Search"]').or_(page.get_by_role("search")).first
                if await search_btn.count() > 0:
                    await search_btn.click()
                    await page.wait_for_timeout(800)
                    search_input = page.get_by_placeholder("Search").or_(page.locator('input[type="search"]')).first
                    await search_input.wait_for(state="visible", timeout=4000)
                else:
                    log("   CHYBA: Vyhledávací pole ani tlačítko se nenašlo. Zkontrolujte stránku SofaScore.")
                    if pause_at_end:
                        input("Stiskněte Enter pro zavření prohlížeče...")
                    return
            await search_input.fill("")
            await search_input.fill(search_query)
            log(f"   Napsáno: '{search_query}'")
            await page.wait_for_timeout(DROPDOWN_WAIT_MS)

            log("3/4 Čekám na dropdown a klikám na první událost (odkaz s /event/ nebo /e/)...")
            first_event = page.locator('a[href*="/event/"]').or_(page.locator('a[href*="/e/"]')).first
            try:
                await first_event.wait_for(state="visible", timeout=8000)
                log("   První odkaz v dropdownu nalezen – klikám.")
                await first_event.click()
            except PlaywrightTimeout:
                log("   CHYBA: Dropdown s odkazem na událost se neobjevil (nebo selektor a[href*='/event/'] nesedí).")
                if pause_at_end:
                    input("Stiskněte Enter pro zavření prohlížeče...")
                return

            log("4/4 Načítám stránku zápasu a čtu skóre...")
            await page.wait_for_load_state("domcontentloaded", timeout=MATCH_PAGE_WAIT_MS)
            await page.wait_for_timeout(3000)
            body_text = await page.evaluate("() => document.body.innerText")
            text_preview = (body_text or "")[:1500]
            m = re.search(r"(\d+)\s*[-–—]\s*(\d+)", text_preview)
            if m:
                log(f"   Nalezeno skóre: {m.group(1)} - {m.group(2)}")
            else:
                log("   Skóre ve tvaru X - Y v textu stránky nenalezeno.")
            mt = re.search(r"\b(\d{1,3}):(\d{2})\b", text_preview)
            if mt:
                log(f"   Nalezen čas: {mt.group(1)}:{mt.group(2)}")
            else:
                log("   Čas ve tvaru MM:SS nenalezen.")

            log("Hotovo. Prohlížeč zůstane otevřený, abyste mohli zkontrolovat stránku.")
            if pause_at_end:
                input("Stiskněte Enter pro zavření prohlížeče...")
            else:
                await page.wait_for_timeout(5000)
        finally:
            await browser.close()
    log("Prohlížeč zavřen.")


def main() -> None:
    parser = argparse.ArgumentParser(description="SofaScore scraper – viditelný prohlížeč pro debug")
    parser.add_argument("--home", default="Slavia Praha", help="Název domácího týmu")
    parser.add_argument("--away", default="Sparta Praha", help="Název hostujícího týmu")
    parser.add_argument("--pause", action="store_true", help="Na konci zastavit a čekat na Enter (prohlížeč otevřen)")
    parser.add_argument("--headless", action="store_true", help="Spustit v pozadí (bez okna)")
    args = parser.parse_args()
    headless = args.headless
    asyncio.run(run(headless=headless, home_team=args.home, away_team=args.away, pause_at_end=args.pause))


if __name__ == "__main__":
    main()
