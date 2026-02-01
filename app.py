from flask import Flask, jsonify, request, render_template, session, redirect, url_for
from flask_cors import CORS
from werkzeug.security import generate_password_hash, check_password_hash
import os
import json
import time
import threading
import uuid

DATA_FILE = os.path.join(os.path.dirname(__file__), 'data.json')
LOCK = threading.Lock()

app = Flask(__name__)
# In production, use a secure, persistent secret key
app.secret_key = os.environ.get('FLASK_SECRET', 'dev-secret-key-change-me')

CORS(app)

def _default_data():
    return {"todos": [], "users": [], "total_seconds": 0}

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

def get_current_user():
    return session.get('user')

def get_owner_id():
    """Returns the user ID if logged in, otherwise None (or anon ID if you want to support that)."""
    user = get_current_user()
    if user:
        return f"user:{user['id']}"
    return None

def format_time(seconds: int) -> str:
    h = seconds // 3600
    m = (seconds % 3600) // 60
    s = seconds % 60
    return f"{h:02d}:{m:02d}:{s:02d}"

# --- Auth Routes ---

@app.route('/api/register', methods=['POST'])
def register():
    payload = request.get_json() or {}
    email = payload.get('email')
    password = payload.get('password')
    
    if not email or not password:
        return jsonify({'error': 'Email and password are required'}), 400
    
    data = load_data()
    # Check if user exists
    if any(u['email'] == email for u in data['users']):
        return jsonify({'error': 'User already exists'}), 409
    
    new_user = {
        'id': str(uuid.uuid4()),
        'email': email,
        'password': generate_password_hash(password)
    }
    
    data['users'].append(new_user)
    save_data(data)
    
    return jsonify({'ok': True, 'message': 'User created successfully'})

@app.route('/api/login', methods=['POST'])
def login():
    payload = request.get_json() or {}
    email = payload.get('email')
    password = payload.get('password')
    
    data = load_data()
    user = next((u for u in data['users'] if u['email'] == email), None)
    
    if user and check_password_hash(user['password'], password):
        # Store minimal info in session
        session['user'] = {'id': user['id'], 'email': user['email']}
        return jsonify({'ok': True})
    
    return jsonify({'error': 'Invalid email or password'}), 401

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

@app.route('/api/me')
def me():
    user = get_current_user()
    if user:
        return jsonify({'ok': True, 'user': user})
    return jsonify({'ok': False})

# --- Todo API Routes ---

@app.route('/api/todos', methods=['GET'])
def get_todos():
    owner = get_owner_id()
    if not owner:
        return jsonify([]), 401
        
    data = load_data()
    filtered = [t for t in data['todos'] if t.get('owner') == owner]
    # Calculate live time for running timers so frontend gets accurate data on refresh
    now = time.time()
    for t in filtered:
        if t.get('timerRunning') and t.get('last_started_at'):
            # Note: We don't update the DB here, just the display value
            pass 
    return jsonify(filtered)

@app.route('/api/todos', methods=['POST'])
def create_todo():
    owner = get_owner_id()
    if not owner:
        return jsonify({'error': 'Unauthorized'}), 401

    payload = request.get_json() or {}
    text = payload.get('item')
    if not text:
        return jsonify({'error': 'Missing item text'}), 400

    data = load_data()
    item = {
        'id': int(time.time() * 1000),
        'item': text,
        'status': False,
        'timeSpent': 0,
        'timerRunning': False,
        'last_started_at': None,
        'owner': owner
    }
    data['todos'].insert(0, item)
    save_data(data)
    return jsonify(item), 201

@app.route('/api/todos/<int:task_id>', methods=['PUT'])
def update_todo(task_id):
    owner = get_owner_id()
    if not owner: return jsonify({'error': 'Unauthorized'}), 401

    payload = request.get_json() or {}
    data = load_data()
    
    for t in data['todos']:
        if t['id'] == task_id:
            if t.get('owner') != owner:
                return jsonify({'error': 'Forbidden'}), 403
            
            if 'item' in payload: t['item'] = payload['item']
            if 'status' in payload: t['status'] = bool(payload['status'])
            
            save_data(data)
            return jsonify(t)
    return jsonify({'error': 'Not found'}), 404

@app.route('/api/todos/<int:task_id>', methods=['DELETE'])
def delete_todo(task_id):
    owner = get_owner_id()
    if not owner: return jsonify({'error': 'Unauthorized'}), 401

    data = load_data()
    for i, t in enumerate(data['todos']):
        if t['id'] == task_id:
            if t.get('owner') != owner:
                return jsonify({'error': 'Forbidden'}), 403
            data['todos'].pop(i)
            save_data(data)
            return jsonify({'status': 'deleted'})
    return jsonify({'error': 'Not found'}), 404

@app.route('/api/todos/<int:task_id>/action', methods=['POST'])
def todo_action(task_id):
    owner = get_owner_id()
    if not owner: return jsonify({'error': 'Unauthorized'}), 401

    payload = request.get_json() or {}
    action = payload.get('action')
    data = load_data()
    now = time.time()
    
    for t in data['todos']:
        if t['id'] == task_id:
            if t.get('owner') != owner:
                return jsonify({'error': 'Forbidden'}), 403
                
            if action == 'start':
                if not t.get('timerRunning'):
                    t['timerRunning'] = True
                    t['last_started_at'] = now
            elif action == 'pause':
                if t.get('timerRunning'):
                    last = t.get('last_started_at') or now
                    elapsed = int(now - last)
                    t['timeSpent'] = (t.get('timeSpent', 0) or 0) + elapsed
                    t['timerRunning'] = False
                    t['last_started_at'] = None
            elif action == 'reset':
                t['timeSpent'] = 0
                t['timerRunning'] = False
                t['last_started_at'] = None
            else:
                return jsonify({'error': 'Unknown action'}), 400
                
            save_data(data)
            return jsonify(t)
    return jsonify({'error': 'Not found'}), 404

@app.route('/api/total-time', methods=['GET'])
def get_total_time():
    owner = get_owner_id()
    if not owner: return jsonify({'total_seconds': 0, 'formatted': '00:00:00'})

    data = load_data()
    now = time.time()
    total = 0
    # Calculate total only for this user
    for t in data['todos']:
        if t.get('owner') == owner:
            ts = t.get('timeSpent', 0) or 0
            if t.get('timerRunning') and t.get('last_started_at'):
                ts += int(now - t.get('last_started_at'))
            total += ts
    return jsonify({'total_seconds': total, 'formatted': format_time(total)})

@app.route('/')
def index():
    return render_template('index.html')

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)