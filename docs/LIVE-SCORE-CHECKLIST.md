# Zobrazení skóre u všech zápasů – co je potřeba

## Co nám chybí, aby to fungovalo (kontrolní seznam)

Aby se skóre **opravdu zobrazovalo** v UI, musí platit **všechno** níže. Projděte body v pořadí:

| # | Co zkontrolovat | Jak ověřit | Řešení |
|---|------------------|------------|--------|
| 1 | **Backend běží** | Otevřete http://127.0.0.1:15555/docs | Spusťte backend (např. `run-backend.bat` nebo `SPUSTIT-SYSTEM.bat`) |
| 2 | **Scheduler běží a vidí tikety** | GET http://127.0.0.1:15555/api/debug/live-score-status | `tickets_in_live_window` > 0 znamená, že scheduler má co stahovat. Pokud 0 → žádný tiket není v „live“ okně (viz bod 3 a 4). |
| 3 | **Tikety mají vyplněný `event_date`** | GET http://127.0.0.1:15555/api/debug/overlay-feed → v `sample` u tiketu je `event_date` | Importujte tikety z extension z **detailu** tiketu (Tipsport/Betano/Fortuna), aby extension poslal čas zápasu. |
| 4 | **Zápas už „běží“ (v časovém okně)** | V overlay je tiket v sekci **„Právě hraje“**, ne jen „Vsazené“ | Scheduler stahuje skóre jen pokud zápas už začal a není starší než 2,5 h. Ověřte čas zápasu a že je v UTC správně (import převádí na UTC). |
| 5 | **Playwright + Chromium** | V adresáři backendu: `venv\Scripts\python.exe -m playwright install chromium` | Spusťte `install-backend.bat` nebo příkaz výše. Bez toho SofaScore i iFortuna scraper selžou. |
| 6 | **SofaScore scraper najde zápas** | V logu backendu: „ticket X skóre Y:Z (SofaScore)“ nebo „Dropdown s událostmi se neobjevil“ / „Skóre na stránce nenalezeno“ | Na sofascore.com se může změnit struktura (vyhledávací pole, dropdown, stránka zápasu). Pokud scraper vždy selže, je potřeba **znovu zkontrolovat selektory** na živém webu a upravit `sofascore_live_scraper.py`. |
| 7 | **Tabulka `live_scores` existuje** | Migrace: `alembic upgrade head` v backendu | Při čisté instalaci spusťte migrace. |

**Nejčastější důvody, proč stále vidíte „— : —“:**

- **Žádný tiket v „live“ okně** – v `/api/debug/live-score-status` je `tickets_in_live_window: 0`. Buď nemáte tikety s `event_date`, nebo zápasy ještě nezačaly / už skončily před víc než 2,5 h.
- **SofaScore scraper selhává** – na stránce SofaScore se nenašlo vyhledávací pole, dropdown nebo skóre. V `scheduler.last_error` uvidíte konkrétní hlášku. **Pro kontrolu kroků v prohlížeči** spusťte v adresáři backend: **`DEBUG-SOFASCORE-BROWSER.bat`** (nebo `venv\Scripts\python.exe scripts\debug_sofascore_browser.py --pause`). Otevře se viditelný Chromium, uvidíte vyhledání, dropdown a stránku zápasu; s `--pause` zůstane okno otevřené do stisku Enter. Podle toho pak upravte selektory ve `app/services/sofascore_live_scraper.py`.
- **Playwright není nainstalovaný** – první běh scraperu spadne s chybou o chybějícím browseru. Nainstalujte Chromium (bod 5).

---

## Co už v systému je

- **Backend**: Scheduler každou 1 min projde tikety s `event_date`, pro „běžící“ zápasy (event_date v minulosti, max 150 min) zavolá zdroj skóre a uloží do `live_scores`.
- **API**: `GET /api/live/scores?ticket_ids=1,2,3` vrací skóre a herní čas pro zadané tikety.
- **Overlay**: V sekci „Právě hraje“ u každého tiketu volá toto API a zobrazuje řádek „Skóre: X : Y · 67'“ (nebo „— : —“, pokud data ještě nejsou).
- **Zdroj skóre**: **Hlavní zdroj: SofaScore.com** (Playwright – vyhledání „Domácí - Hosté“, výběr 1. události, čtení skóre a času ze stránky zápasu). Při neúspěchu: u fotbalu **football-data.org** API, pak **iFortuna.cz**; u ostatních sportů přímo **iFortuna.cz**.
- **Čas:** `event_date` se při importu (Tipsport/Betano/Fortuna) ukládá v **UTC**; scheduler porovnává s `datetime.utcnow()`.

---

## Co může chybět (proč nevidíte skóre u všech zápasů)

### 1. Backend běží a scheduler je zapnutý

- Při startu backendu (`SPUSTIT-SYSTEM.bat` → `run-backend.bat`) se v `main.py` volá `start_live_score_scheduler()`.
- Pokud backend neběží nebo spadl, skóre se nestahují ani neukládají.

**Kontrola:** Backend odpovídá na http://127.0.0.1:15555 a v overlay je v nastavení stejná API URL.

**Diagnostika:** Otevřete **http://127.0.0.1:15555/api/debug/live-score-status**. Zobrazí se:
- `live_scores_count` – počet záznamů v tabulce (pokud 0, scheduler zatím nic nezapsal),
- `tickets_in_live_window` – počet tiketů, které scheduler považuje za „právě hraje“ (event_date v okně),
- `scheduler.last_run_utc` – kdy naposledy job běžel,
- `scheduler.last_error` – poslední chyba ze scraperu (SofaScore / football-data / iFortuna). Pokud je `tickets_in_live_window` > 0 a `live_scores_count` zůstává 0, zkontrolujte `last_error` a Playwright (install chromium).

---

### 2. Playwright + Chromium nainstalované

- Scraper používá **Playwright** a prohlížeč **Chromium**.
- Při první instalaci je potřeba spustit:  
  `install-backend.bat`  
  (na konci volá `playwright install chromium`).

**Kontrola:** V adresáři backendu:  
`venv\Scripts\python.exe -m playwright install chromium`  
(bez chyby).

---

### 3. U každého tiketu je vyplněný čas zápasu (`event_date`)

- Scheduler bere jen tikety, které mají **`event_date`** (čas začátku zápasu).
- Bez `event_date` se tiket do „běžících“ nedostane a skóre se pro něj nestahuje.

**Kde se bere:** Při importu z extension (Tipsport/Betano/Fortuna) – z detailu nebo ze stránky. Pokud extension nepošle `event_date` / `event_start_at`, backend ho nemá.

**Kontrola:** V DB nebo v API odpovědi u tiketu má být pole `event_date` (ne prázdné). V overlay u tiketu vidíte čas typu „Dnes 22:30“.

---

### 4. Zápas už „běží“ (časově v okně)

- Skóre se stahuje jen pokud:  
  **event_date ≤ teď ≤ event_date + 150 min**  
  (zápas už začal a není starší než 2,5 h).
- V overlay jde tiket do sekce „Právě hraje“ podle stejné logiky (event_date v minulosti, max 2,5 h).

**Časové pásmo:** Backend ukládá `event_date` v **UTC** (při importu z extension se lokální čas CZ převede na UTC). Overlay zobrazuje čas v lokálním čase prohlížeče. Porovnání „už běží?“ je v backendu vždy v UTC.

**Proč u některých nevidíte skóre:** Zápas ještě nezačal (jen „Vsazené – zápas nezačal“), nebo už je starší než 150 min – pak se skóre přestane stahovat a v „Právě hraje“ už tiket není.

---

### 5. Zápas je na SofaScore / football-data.org / iFortuna

- **Všechny sporty:** Scheduler nejdřív zkouší **SofaScore.com** (vyhledání podle názvů týmů, výběr první události, skóre a čas na stránce zápasu). Pokud SofaScore nenajde nebo nevrátí data: u **fotbalu** pak **football-data.org** (API klíč volitelný), poté **iFortuna.cz**; u ostatních sportů přímo **iFortuna.cz**.

**Omezení:** Skóre máte u zápasů, které SofaScore (nebo fallback) zobrazuje.

---

### 6. Shoda názvů týmů

- Scraper hledá na stránce text podle **home_team** a **away_team** z tiketu (normalizace, bez diakritiky).
- Pokud se názvy liší od těch na iFortuna (např. „AC Milan“ vs „Milan“, zkratky), zápas se nemusí najít.

**Možné zlepšení:** Doplnit mapování názvů týmů (aliasy) nebo mírně uvolnit porovnávání.

---

### 7. Tabulka `live_scores` a migrace

- Data skóre jsou v tabulce **`live_scores`** (Alembic migrace `add_live_scores_table`).
- Při čisté instalaci je potřeba spustit migrace:  
  `alembic upgrade heads`  
  (run-backend.bat to před startem volá).

**Kontrola:** V DB existuje tabulka `live_scores` s sloupci `ticket_id`, `score_home`, `score_away`, `match_time`, `last_updated`.

---

## Zdroje skóre (pořadí ve scheduleru)

| Zdroj | Typ | Poznámka |
|-------|-----|----------|
| **SofaScore.com** | Scraping (Playwright) | **Hlavní zdroj:** vyhledání „Domácí - Hosté“, 1. událost, skóre a čas na stránce zápasu. |
| **football-data.org** | HTTP API | Fallback pro fotbal (po SofaScore); vyžaduje `FOOTBALL_DATA_ORG_API_KEY`. |
| **iFortuna.cz** | Scraping (Playwright) | Fallback pro všechny sporty při neúspěchu SofaScore (a u fotbalu po football-data.org). |

**Jiné zdroje (neimplementované):** Tipsport, Betano – vyžadovaly by vlastní scraper.

---

## Rychlý checklist

| Krok | Kontrola |
|------|----------|
| Backend běží | http://127.0.0.1:15555 funguje |
| Diagnostika live skóre | GET /api/debug/live-score-status – `tickets_in_live_window`, `live_scores_count`, `scheduler.last_run_utc`, `scheduler.last_error` |
| Playwright Chromium | Po `install-backend.bat` bez chyby (pro iFortuna) |
| Fotbal – API klíč | `FOOTBALL_DATA_ORG_API_KEY` v .env/config (volitelné, pro fotbal před iFortuna) |
| Tikety mají `event_date` | V overlay vidíte čas zápasu (např. „Dnes 22:30“); ukládá se v UTC |
| Zápas v čase „běží“ | Tiket je v sekci „Právě hraje“, ne jen „Vsazené“ |
| SofaScore / fallback má zápas | Hlavní: sofascore.com (search); fallback: football-data.org (fotbal), iFortuna |
| Overlay obnoven | Po načtení dat z API se zobrazí „Skóre: X : Y“ nebo „— : —“ |

Pokud všechno výše platí a u konkrétního zápasu skóre stále není, může jít o neshodu názvů týmů nebo o to, že ani football-data.org ani iFortuna daný zápas v live nemají.
