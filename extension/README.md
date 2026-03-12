## tiketApp – rozšíření pro import tiketů

Tato složka obsahuje **rozšíření pro prohlížeč** (Chrome / Chromium / Edge / Comet), které:

- na stránkách Tipsport, Betano a Fortuna vloží tlačítko **„Nahrát tiket“**,
- z HTML stránky vyčte údaje o tiketech,
- odešle je do **tiketApp API** na endpoint `/api/import/tipsport/scrape` (příp. `/import/betano/scrape`, `/import/fortuna/scrape`),
- backend provede **deduplikaci** a uloží jen nové tikety.

Rozšíření používá vlastní identifikátory: storage `tiketapp_api_url`, `tiketapp_unresolved_tickets`, message typy `tiketapp-import-tickets`, `tiketapp-create-preview`, `tiketapp-live-tick`, `tiketapp-live-link`, `tiketapp-live-state`.

---

### 1. Jak extension nainstalovat (Chrome / Edge / Comet)

1. Otevři `chrome://extensions` (nebo ekvivalent v prohlížeči).
2. Zapni **Developer mode** (Režim pro vývojáře).
3. Klikni na **Load unpacked** / **Načíst rozbalené**.
4. Vyber složku:

   - `tipsport-scraper-extension/` v rootu projektu.

5. Po instalaci otevři stránku s přehledem tiketů na Tipsport / Betano / Fortuna – nahoře uprostřed se zobrazí tlačítko **„Nahrát tiket“** (tiketApp styl).

**API URL** se nastavuje v Nastavení rozšíření (pravý klik na ikonu → Možnosti): uloží se do `chrome.storage.local` pod klíčem `tiketapp_api_url`. Výchozí je `http://127.0.0.1:15555/api`.

---

### 2. Jak přemapovat selektory na Tipsport DOM

V souboru `content.js` jsou funkce pro scrapování podle konkrétních selektorů Tipsport / Betano / Fortuna. Při změně layoutu stránek sázkových kanceláří je potřeba upravit selektory v příslušných blocích (Tipsport, Betano, Fortuna) a znovu otestovat tlačítko **„Nahrát tiket“**.

---

### 3. Jaká data extension posílá do backendu

Struktura pole `tickets` v požadavku na `/api/import/tipsport/scrape` odpovídá schématu `TipsportScrapeTicketIn`:

```jsonc
{
  "tickets": [
    {
      "home_team": "Philadelphia",
      "away_team": "Georgia",
      "sport_label": "Tenis",
      "market_label_raw": null,
      "selection_raw": "Vítěz zápasu: Team Voca",
      "ticket_type_raw": "SÓLO",
      "status_raw": "Prohra",
      "stake": 75,
      "payout": 0,
      "odds": 2.35,
      "placed_at": "2024-02-27T22:13:00"
    }
  ]
}
```

Backend si tato pole přemapuje na interní `TicketCreate`:

- `sport_label` → `sport_id` (tabulka `sports`),
- `ticket_type_raw` („AKU“/„SÓLO“) → `ticket_type` (`aku`/`solo`),
- `status_raw` → `status` (`won`/`lost`/`open`/`void`),
- `selection_raw` + `market_label_raw` → `selection` a `market_label` (pokud `selection_raw` obsahuje `X: Y`, rozdělí se na `market_label="X"` a `selection="Y"`),
- `stake`, `payout`, `odds` → číselná pole tiketu,
- `placed_at` → `event_date`.

---

### 4. Dedup logika v backendu

Endpoint `/api/import/tipsport/scrape` (router `tipsport_import.py`) dělá pro každý tiket:

1. Najde `bookmaker_id` pro **Tipsport**.
2. Přemapuje vstup na `TicketCreate`.
3. Zkusí najít **duplicitní tiket**:

   - stejný `bookmaker_id`,
   - stejné `home_team` a `away_team`,
   - stejný `stake` a `odds`,
   - pokud je k dispozici `event_date`, tak v časovém okně ±10 minut.

4. Pokud takový tiket najde → výsledek `status="skipped"`, tiket se znovu nevytváří.
5. Pokud ne → zavolá standardní `create_ticket` logiku a tiket uloží.

Odpověď má tvar `TipsportScrapeResponse`:

```jsonc
{
  "created": 7,
  "skipped": 3,
  "errors": 0,
  "results": [
    { "index": 0, "status": "created", "ticket_id": 101 },
    { "index": 1, "status": "skipped", "ticket_id": 42, "message": "Tiket již v databázi existuje (duplicitní)." }
  ]
}
```

---

### 5. Betano – historie sázek (Otevřeno / Vyhodnoceno)

Pro **Live** (otevřené tikety) rozšíření při Historie sázek automaticky:
- přepne na záložku **Otevřeno** (tlačítko `bethistory-open-button` nebo text „Otevřeno“); pokud ho nenajde, přesměruje na `.../myaccount/bethistory/open` a po načtení je potřeba znovu kliknout na **Live**;
- pokud na stránce Historie není žádná karta, zkusí načíst tikety z bočního panelu „Moje sázky“.

Pro **Nahrát tiket** (import z aktuálního pohledu):
- **Otevřeno** – zvolte filtr „Otevřeno“ a klikněte na **Nahrát tiket**.
- **Vyhodnoceno** – zvolte „Vyhodnoceno“, nechte načíst seznam, pak **Nahrát tiket**.

Backend provede kontrolu duplicit podle `betano_key`; již naimportované tikety se přeskočí.

---

### 6. Tipsport – AKU/KOMBI z detailu tiketu

Pokud z přehledu „Moje tikety“ nejsou nohy AKU načtené správně, můžete tiket **rozkliknout** a načíst ho přímo z detailu:

1. Na Tipsportu otevřete **detail tiketu** (klik na AKU/KOMBI → stránka `/tiket?idu=...&idb=...&hash=...`).
2. Na stránce detailu se zobrazí tlačítko **Live** (tiketApp).
3. Klikněte na **Live** – rozšíření načte celý tiket včetně noh a odešle ho do tiketApp API s `overlay_sync=true`.
4. V aplikaci tiketApp (overlay) se tiket zobrazí jako jeden blok s rozepsanými nohami.

Data se berou z bloků `[data-atid="ticketDetailBet"]`; backend vytvoří rodičovský AKU záznam a jednotlivé nohy.

---

### 7. Co případně doladit dál

- API URL je konfigurovatelné v Možnostech rozšíření (`tiketapp_api_url` v `chrome.storage.local`).
- Vylepšit mapování sportů (Tipsport/Betano/Fortuna → interní `Sport`).
- Další úpravy scrapování podle změn layoutu sázkových kanceláří.

