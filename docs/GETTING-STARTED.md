# Getting Started – Sports Ticket App (TiketApp)

This guide explains how to set up and run the Sports Ticket App on Windows (backend, overlay, and Chrome extension) in English.

---

## 1. Prerequisites

Install the following on your Windows 10/11 machine:

| Requirement | Purpose | Where to get it |
|-------------|---------|------------------|
| **Python 3.10+** | Backend API, scrapers, Playwright | [python.org](https://www.python.org/downloads/) or `winget install Python.Python.3.11` |
| **Node.js** (LTS) | Overlay app (Vite, Tauri dev) | [nodejs.org](https://nodejs.org/) |
| **PostgreSQL** | Backend database | [postgresql.org](https://www.postgresql.org/download/windows/) or e.g. Docker |
| **Chrome** | Browser extension | [google.com/chrome](https://www.google.com/chrome/) |

Optional (only if you want to build the overlay as a standalone .exe):

- **Rust** – [rustup.rs](https://rustup.rs/)
- **Tauri CLI** – `cargo install tauri-cli` or `npm install -g @tauri-apps/cli`

---

## 2. Clone or download the repository

```bash
git clone https://github.com/toz-panzmoravy/-Sports-TicketApp.git
cd -Sports-TicketApp
```

Or download and extract the ZIP from the GitHub repo.

---

## 3. Backend setup

### 3.1 One-time installation

Double-click **`install-backend.bat`** in the project root. This script will:

1. Check for Python.
2. Create a virtual environment in `backend/venv`.
3. Install packages from `backend/requirements.txt`.
4. Install Playwright’s Chromium (for live score scraping).

Wait until it finishes without errors.

### 3.2 Database and configuration

1. Create a PostgreSQL database (e.g. `bettracker`) and a user with access to it.

2. Copy the example env file:
   ```text
   copy backend\.env.example backend\.env
   ```

3. Edit **`backend/.env`** and set at least:
   ```env
   DATABASE_URL=postgresql://USER:PASSWORD@localhost:5432/bettracker
   ```
   Replace `USER`, `PASSWORD`, and `bettracker` with your actual database name and credentials.

4. (Optional) For football live scores via [football-data.org](https://www.football-data.org/), register and add:
   ```env
   FOOTBALL_DATA_ORG_API_KEY=your_api_key
   ```

5. Apply migrations (from project root):
   ```bash
   backend\venv\Scripts\python.exe -m alembic upgrade heads
   ```
   Or run **`run-backend.bat`** once; it runs migrations before starting the server.

---

## 4. Running the system

### 4.1 Start backend and overlay

Double-click **`SPUSTIT-SYSTEM.bat`**. This will:

1. Start the **backend** at **http://127.0.0.1:15555**.
2. Start the **overlay** app in a separate window.

If you see “run install-backend.bat first”, run **`install-backend.bat`** and then try again.

### 4.2 Start components manually (optional)

- **Backend only:** **`run-backend.bat`**  
  API: http://127.0.0.1:15555  
  Docs: http://127.0.0.1:15555/docs  

- **Overlay only:** **`run-overlay.bat`**  
  Requires Node.js; from `overlay` folder it runs `npm run tauri:dev`.  
  First time in `overlay`: run `npm install`.

---

## 5. Chrome extension

1. Open Chrome and go to **`chrome://extensions/`**.
2. Turn on **Developer mode** (top right).
3. Click **Load unpacked**.
4. Select the **`extension`** folder inside the project (the one that contains `manifest.json`).

The extension will then be available on Tipsport, Betano, and iFortuna pages.

---

## 6. Using the app

1. **Backend + overlay** must be running (e.g. via `SPUSTIT-SYSTEM.bat`).
2. Open a bookmaker site (Tipsport / Betano / iFortuna) in Chrome and go to the page where your **open or live tickets** are visible.
3. Click the **LIVE** (or overlay) button in the extension to send tickets to the backend.
4. The **overlay** window will show “Vsazené – zápas nezačal” (upcoming) and “Právě hraje” (live). Use the overlay settings (gear icon) to keep **API URL** as `http://127.0.0.1:15555/api`.
5. You can pin the overlay window “always on top” so it stays visible over the browser.

---

## 7. Troubleshooting

| Problem | What to do |
|--------|------------|
| **Backend won’t start** | Run `run-backend.bat` and check the window for errors. Ensure port **15555** is free and `DATABASE_URL` in `backend/.env` is correct. |
| **No tickets in overlay** | Make sure you’re on the page with **open/live** tickets and clicked **LIVE** in the extension. Check T/B/F filters in the overlay. |
| **Overlay doesn’t start** | In the `overlay` folder run `npm install`, then from the project root run `run-overlay.bat` again. |
| **“Python not found”** | Install Python 3.10+ and ensure “Add Python to PATH” was checked. Or use `py -3` if you use the Python launcher. |
| **Playwright / live score errors** | Run again: `backend\venv\Scripts\python.exe -m playwright install chromium`. |
| **Empty overlay window** | Install [WebView2 Runtime](https://developer.microsoft.com/en-us/microsoft-edge/webview2/#download-section) if missing. Rebuild overlay if needed (`npm run build` and `npx tauri build` in `overlay`). |

---

## 8. Building the overlay as .exe (optional)

To build a standalone overlay executable:

1. Install Rust and Tauri CLI (see Prerequisites).
2. In the **`overlay`** folder:
   ```bash
   npm install
   npm run build
   npx tauri build
   ```
3. The executable is under e.g.  
   `overlay/src-tauri/target/release/bettracker-overlay.exe`  
   Installers (NSIS/MSI) are in `overlay/src-tauri/target/release/bundle/`.

For more overlay details (icons, dev mode), see **`overlay/README.md`**.

---

## 9. API and ports

- **Backend API:** http://127.0.0.1:15555  
- **API docs (Swagger):** http://127.0.0.1:15555/docs  
- **Overlay dev (Vite):** http://localhost:5173 (when running `npm run dev` in `overlay`)

The extension and overlay are preconfigured to use `http://127.0.0.1:15555/api`. Change this only if you run the backend on another host or port.
