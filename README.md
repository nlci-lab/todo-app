# Todo App (UI + Python Backend)

A modern, single-file todo app UI with per-task timers and a minimal Flask backend for persistent storage.

## Project highlights

- Professional UI (responsive, accessible, polished interactions)
- Per-task timers (start / pause / reset) with HH:MM:SS display
- Cumulative total time in the header
- Local persistence via server-side `data.json` (created automatically)
- Lightweight Flask REST API to create, read, update, and delete todos
- App page served from `templates/index.html` (server-rendered)

## Quick start (development)

Prerequisites:
- Python 3.8+
- (Optional) Git for version control

Steps:
1. Create and activate a virtual environment:

```powershell
python -m venv .venv
.venv\Scripts\Activate
```

2. Install dependencies:

```powershell
pip install -r requirements.txt
```

3. Start the backend (development mode):

```powershell
python app.py
```

4. Open the app in your browser:

```
http://127.0.0.1:5000/
```

The backend will create `data.json` in the project root on first run.

## API Reference

Base URL: `http://127.0.0.1:5000`

- GET `/api/todos` — return JSON array of todos
- POST `/api/todos` — create todo, body: `{ "item": "text" }`
- PUT `/api/todos/<id>` — update fields (allowed: `item`, `status`, `timeSpent`, `timerRunning`)
- DELETE `/api/todos/<id>` — delete task (subtracts its time from total)
- POST `/api/todos/<id>/action` — body: `{ "action": "start|pause|reset|complete" }`
- POST `/api/todos/<id>/tick` — increment that task by one second and update total
- GET `/api/total-time` — return `{ total_seconds, formatted }`

Examples (curl):

```bash
curl -X POST -H "Content-Type: application/json" -d '{"item":"Write tests"}' http://127.0.0.1:5000/api/todos
curl http://127.0.0.1:5000/api/todos
curl -X POST -H "Content-Type: application/json" -d '{"action":"start"}' http://127.0.0.1:5000/api/todos/1670000000000/action
```

## Front-end notes

- UI lives at `templates/index.html` (single-file HTML + inline CSS + JS).
- Currently the front-end uses `localStorage` for offline convenience. You can migrate it to use the backend by replacing localStorage operations with fetch() calls to the API endpoints above.
- If you want initial server-side rendering of todos, we can embed the initial state into the template with `render_template`.

## File structure

```
/ (project root)
├─ app.py                 # Flask backend
├─ data.json              # Created on first run (persistent store)
├─ requirements.txt       # Python dependencies
├─ templates/
│  └─ index.html          # Single-file UI template
├─ README.md              # This document
```

## Development tips

- To remove old/deprecated docs (already replaced in the repo), run locally:

```powershell
git rm README-backend.md prd.md
git commit -m "Remove duplicate docs; consolidate into README.md"
```

- To run the server in production, consider running with Gunicorn and a process supervisor:

```bash
pip install gunicorn
gunicorn -w 4 -b 0.0.0.0:8000 app:app
```

## Tests & QA

- Manual QA: verify CRUD operations via UI and direct API calls.
- Ensure timers still continue or are restorable on page reload.

## License & Credits

- MIT License (change or add as needed)
- UI/JS originally adapted from Sharathchandar.K's example; improved and integrated with Flask backend

---

If you'd like, I can:
- update the front-end to use the REST API (replace localStorage), or
- add automated tests and simple CI config for the repo.

