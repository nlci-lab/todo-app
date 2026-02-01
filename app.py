from flask import Flask, jsonify, request, abort, send_from_directory
from flask_cors import CORS
import os
import json
import time
import threading

DATA_FILE = os.path.join(os.path.dirname(__file__), 'data.json')
LOCK = threading.Lock()

app = Flask(__name__)

CORS(app)


def _default_data():
    return {"todos": [], "total_seconds": 0}


def load_data():
    if not os.path.exists(DATA_FILE):
        save_data(_default_data())
    with LOCK:
        with open(DATA_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)


def save_data(data):
    with LOCK:
        with open(DATA_FILE, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2)


def format_time(seconds: int) -> str:
    h = seconds // 3600
    m = (seconds % 3600) // 60
    s = seconds % 60
    return f"{h:02d}:{m:02d}:{s:02d}"


@app.route('/api/todos', methods=['GET'])
def get_todos():
    data = load_data()
    return jsonify(data['todos'])


@app.route('/api/todos', methods=['POST'])
def create_todo():
    payload = request.get_json() or {}
    text = payload.get('item')
    if not text:
        return jsonify({'error': 'Missing item text'}), 400

    data = load_data()
    task_id = int(time.time() * 1000)
    item = {
        'id': task_id,
        'item': text,
        'status': False,
        'timeSpent': 0,
        'timerRunning': False
    }
    data['todos'].insert(0, item)
    save_data(data)
    return jsonify(item), 201


@app.route('/api/todos/<int:task_id>', methods=['PUT'])
def update_todo(task_id):
    payload = request.get_json() or {}
    data = load_data()
    for t in data['todos']:
        if t['id'] == task_id:
            # update allowed fields
            for key in ('item', 'status', 'timeSpent', 'timerRunning'):
                if key in payload:
                    t[key] = payload[key]
            save_data(data)
            return jsonify(t)
    return jsonify({'error': 'Not found'}), 404


@app.route('/api/todos/<int:task_id>', methods=['DELETE'])
def delete_todo(task_id):
    data = load_data()
    for i, t in enumerate(data['todos']):
        if t['id'] == task_id:
            # subtract time from total_seconds
            time_to_subtract = t.get('timeSpent', 0) or 0
            data['total_seconds'] = max(0, data.get('total_seconds', 0) - time_to_subtract)
            data['todos'].pop(i)
            save_data(data)
            return jsonify({'status': 'deleted'})
    return jsonify({'error': 'Not found'}), 404


@app.route('/api/todos/<int:task_id>/action', methods=['POST'])
def todo_action(task_id):
    payload = request.get_json() or {}
    action = payload.get('action')
    if not action:
        return jsonify({'error': 'Missing action'}), 400

    data = load_data()
    for t in data['todos']:
        if t['id'] == task_id:
            if action == 'start':
                t['timerRunning'] = True
            elif action == 'pause':
                t['timerRunning'] = False
            elif action == 'reset':
                # subtract previous time
                prev = t.get('timeSpent', 0) or 0
                data['total_seconds'] = max(0, data.get('total_seconds', 0) - prev)
                t['timeSpent'] = 0
                t['timerRunning'] = False
            elif action == 'complete':
                t['status'] = True
                t['timerRunning'] = False
            else:
                return jsonify({'error': 'Unknown action'}), 400
            save_data(data)
            return jsonify(t)
    return jsonify({'error': 'Not found'}), 404


@app.route('/api/todos/<int:task_id>/tick', methods=['POST'])
def todo_tick(task_id):
    """Increment a task's time by one second and update total_seconds.
    Call this from the client each second if the client runs timers locally.
    """
    data = load_data()
    for t in data['todos']:
        if t['id'] == task_id:
            t['timeSpent'] = (t.get('timeSpent', 0) or 0) + 1
            data['total_seconds'] = data.get('total_seconds', 0) + 1
            save_data(data)
            return jsonify({'timeSpent': t['timeSpent'], 'total_seconds': data['total_seconds']})
    return jsonify({'error': 'Not found'}), 404


@app.route('/api/total-time', methods=['GET'])
def get_total_time():
    data = load_data()
    total = int(data.get('total_seconds', 0) or 0)
    return jsonify({'total_seconds': total, 'formatted': format_time(total)})


@app.route('/')
def index():
    """Serve the single-file index.html from the project root."""
    return send_from_directory(os.path.dirname(__file__), 'index.html')


@app.route('/<path:path>')
def static_proxy(path):
    """Fallback to serve static files (CSS, JS) from the project root if requested."""
    return send_from_directory(os.path.dirname(__file__), path)


if __name__ == '__main__':
    print('Starting backend on http://127.0.0.1:5000')
    app.run(host='127.0.0.1', port=5000, debug=True)
