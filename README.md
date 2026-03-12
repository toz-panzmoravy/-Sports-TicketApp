# Sports Ticket App (TiketApp)

A desktop and browser-based system for tracking sports betting tickets from **Tipsport**, **Betano**, and **iFortuna**. It provides a live score overlay, ticket import from bookmaker pages, and a local API for analytics.

## Features

- **Ticket import** – Import tickets from Tipsport, Betano, and iFortuna via a Chrome extension
- **Live overlay** – Tauri desktop window showing active and upcoming tickets, pin-able on top
- **Live scores** – Optional integration with football-data.org and internal scrapers for live match scores
- **REST API** – FastAPI backend on port 15555 for tickets, stats, analytics, and live data

## Repository structure

| Folder / file        | Description |
|----------------------|-------------|
| **backend**          | Python FastAPI API, PostgreSQL, live score scheduler, Playwright scrapers |
| **overlay**          | Tauri + Vite desktop app – ticket list and live overlay window |
| **extension**        | Chrome extension – scrapes tickets from bookmaker sites and sends to API |
| **docs**             | Documentation (e.g. [Getting started](docs/GETTING-STARTED.md)) |
| **install-backend.bat** | One-time setup: Python venv, pip, Playwright |
| **run-backend.bat**  | Starts backend on http://127.0.0.1:15555 |
| **run-overlay.bat**  | Starts overlay app (dev mode) |
| **SPUSTIT-SYSTEM.bat** | Starts backend + overlay together |

## Requirements

- **Windows 10/11**
- **Python 3.10+** – [python.org](https://www.python.org/downloads/) or `winget install Python.Python.3.11`
- **Node.js** (LTS) – for overlay dev/build – [nodejs.org](https://nodejs.org/)
- **Chrome** – for the extension
- **PostgreSQL** – for backend (connection string in backend `.env`)

Optional for overlay .exe build: **Rust** and **Tauri CLI**.

## Quick start

1. **First-time setup:** Run **`install-backend.bat`** (creates venv, installs dependencies, Playwright Chromium).
2. **Configure backend:** Copy `backend/.env.example` to `backend/.env` and set `DATABASE_URL` (and optional `FOOTBALL_DATA_ORG_API_KEY`).
3. **Run the system:** Double-click **`SPUSTIT-SYSTEM.bat`** to start backend and overlay.
4. **Chrome extension:** Open `chrome://extensions/` → Developer mode → Load unpacked → select the **`extension`** folder.
5. **Usage:** Open a bookmaker page with your tickets, click **LIVE** in the extension; tickets appear in the overlay. Keep API URL in overlay settings as `http://127.0.0.1:15555/api`.

For detailed steps, database setup, and troubleshooting, see **[Getting started (English)](docs/GETTING-STARTED.md)**.

## Tech stack

- **Backend:** FastAPI, SQLAlchemy, Alembic, PostgreSQL, Playwright, APScheduler
- **Overlay:** Tauri 2, Vite, Rust
- **Extension:** Chrome Manifest V3, content scripts for Tipsport/Betano/iFortuna

## License

See repository license file if present.
