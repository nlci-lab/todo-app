# Python backend for Todo App

This folder contains a minimal Flask backend exposing a small REST API and file-based storage.

Run locally:

```bash
python -m venv .venv
.venv\Scripts\activate      # PowerShell or cmd on Windows
pip install -r requirements.txt
python app.py
```

API endpoints (base `http://127.0.0.1:5000`):

- `GET /api/todos` — list todos
- `POST /api/todos` — create {"item": "text"}
- `PUT /api/todos/<id>` — update fields (item, status, timeSpent, timerRunning)
- `DELETE /api/todos/<id>` — remove task
- `POST /api/todos/<id>/action` — body {"action":"start|pause|reset|complete"}
- `POST /api/todos/<id>/tick` — increment time by 1s (useful if client ticks locally)
- `GET /api/total-time` — return total seconds and formatted time

The server stores data in `data.json` next to `app.py`.
