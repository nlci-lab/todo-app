from flask import Flask, jsonify, request, abort, render_template, session, url_for, redirect
from flask_cors import CORS
import os
import json
import time
import threading

from authlib.integrations.flask_client import OAuth

DATA_FILE = os.path.join(os.path.dirname(__file__), 'data.json')
LOCK = threading.Lock()

app = Flask(__name__)
# Secret key for session signing - set in environment for production
app.secret_key = os.environ.get('FLASK_SECRET', 'dev-secret')

CORS(app)

# OAuth (Google) setup; requires GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET in env
oauth = OAuth(app)

# Load Google OAuth credentials from environment or local json file (google_client.json).
# WARNING: Do NOT commit real secrets to source control. This file is for local development only.
GOOGLE_CLIENT_ID = os.environ.get('GOOGLE_CLIENT_ID')
GOOGLE_CLIENT_SECRET = os.environ.get('GOOGLE_CLIENT_SECRET')
if not (GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET):
    try:
        cfg_path = os.path.join(os.path.dirname(__file__), 'google_client.json')
        if os.path.exists(cfg_path):
            with open(cfg_path, 'r', encoding='utf-8') as f:
                g = json.load(f)
            # credentials may be under 'web' or top-level keys
            GOOGLE_CLIENT_ID = GOOGLE_CLIENT_ID or g.get('web', {}).get('client_id') or g.get('client_id')
            GOOGLE_CLIENT_SECRET = GOOGLE_CLIENT_SECRET or g.get('web', {}).get('client_secret') or g.get('client_secret')
    except Exception as e:
        print('Error loading google_client.json:', e)

OAUTH_AVAILABLE = bool(GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET)
if not OAUTH_AVAILABLE:
    print('Google OAuth disabled: missing credentials. Set GOOGLE_CLIENT_ID/GOOGLE_CLIENT_SECRET or add google_client.json.')
else:
    print('Google OAuth enabled; client_id=', GOOGLE_CLIENT_ID)
    oauth.register(
        name='google',
        client_id=GOOGLE_CLIENT_ID,
        client_secret=GOOGLE_CLIENT_SECRET,
        server_metadata_url='https://accounts.google.com/.well-known/openid-configuration',
        client_kwargs={'scope': 'openid email profile'},
    )


def _default_data():
    return {"todos": [], "users": [], "total_seconds": 0}


def get_owner_id():
    """Return the current owner id based on login session. If logged in via Google, use 'user:<sub>'."""
    user = session.get('user')
    if user:
        return f"user:{user['sub']}"
    # fallback to anonymous session id
    anon = session.get('anon_id')
    if not anon:
        anon = f"anon:{int(time.time()*1000)}:{os.urandom(4).hex()}"
        session['anon_id'] = anon
    return anon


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
    owner = get_owner_id()
    filtered = [t for t in data['todos'] if t.get('owner') == owner]
    return jsonify(filtered)


@app.route('/api/todos', methods=['POST'])
def create_todo():
    payload = request.get_json() or {}
    text = payload.get('item')
    if not text:
        return jsonify({'error': 'Missing item text'}), 400

    data = load_data()
    task_id = int(time.time() * 1000)
    owner = get_owner_id()
    item = {
        'id': task_id,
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
    payload = request.get_json() or {}
    data = load_data()
    owner = get_owner_id()
    for t in data['todos']:
        if t['id'] == task_id:
            if t.get('owner') != owner:
                return jsonify({'error': 'Forbidden'}), 403
            # update only allowed fields
            if 'item' in payload:
                t['item'] = payload['item']
            if 'status' in payload:
                t['status'] = bool(payload['status'])
            save_data(data)
            return jsonify(t)
    return jsonify({'error': 'Not found'}), 404


@app.route('/api/todos/<int:task_id>', methods=['DELETE'])
def delete_todo(task_id):
    data = load_data()
    owner = get_owner_id()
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
    """Actions: start, pause, reset. Server persists timeSpent and timerRunning, using last_started_at timestamp.
    """
    payload = request.get_json() or {}
    action = payload.get('action')
    if not action:
        return jsonify({'error': 'Missing action'}), 400

    data = load_data()
    owner = get_owner_id()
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
    data = load_data()
    now = time.time()
    total = 0
    for t in data['todos']:
        ts = t.get('timeSpent', 0) or 0
        if t.get('timerRunning') and t.get('last_started_at'):
            ts += int(now - t.get('last_started_at'))
        total += ts
    return jsonify({'total_seconds': total, 'formatted': format_time(total)})




@app.route('/')
def index():
    """Render the index page from templates."""
    return render_template('index.html')


import secrets # Add this import at the top of app.py

@app.route('/login')
def login():
    if not OAUTH_AVAILABLE:
        return "OAuth is not configured", 501
    
    # Generate a random nonce and save it in the session
    nonce = secrets.token_urlsafe(16)
    session['nonce'] = nonce
    
    redirect_uri = url_for('auth_callback', _external=True)
    # Pass the nonce to the authorize_redirect method
    return oauth.google.authorize_redirect(redirect_uri, nonce=nonce)


@app.route('/auth/callback')
def auth_callback():
    if not OAUTH_AVAILABLE:
        return redirect(url_for('index'))
    
    # 1. Get the access token
    token = oauth.google.authorize_access_token()
    
    # 2. Retrieve the nonce we stored in the session during the /login step
    nonce = session.pop('nonce', None)
    
    # 3. Pass the nonce to parse_id_token to fix the TypeError
    userinfo = oauth.google.parse_id_token(token, nonce=nonce)
    
    if not userinfo:
        return redirect(url_for('index'))

    # Save or update user in data.json
    data = load_data()
    uid = userinfo.get('sub')
    exists = next((u for u in data['users'] if u.get('sub') == uid), None)
    if not exists:
        data['users'].append({
            'sub': uid, 
            'email': userinfo.get('email'), 
            'name': userinfo.get('name')
        })
        save_data(data)

    session['user'] = {'sub': uid, 'email': userinfo.get('email'), 'name': userinfo.get('name')}
    return redirect(url_for('index'))


@app.route('/logout')
def logout():
    session.pop('user', None)
    return redirect(url_for('index'))


@app.route('/api/me', methods=['GET'])
def api_me():
    u = session.get('user')
    if not u:
        return jsonify({'ok': False, 'user': None})
    return jsonify({'ok': True, 'user': u})


@app.route('/_oauth_debug', methods=['GET'])
def oauth_debug():
    """Debug endpoint to show OAuth config used by this process (non-secret values only)."""
    return jsonify({
        'oauth_available': OAUTH_AVAILABLE,
        'client_id': GOOGLE_CLIENT_ID,
        'redirect_uri': url_for('auth_callback', _external=True)
    })


if __name__ == '__main__':
    print('Starting backend on http://127.0.0.1:5000')
    if 'GOOGLE_CLIENT_ID' in globals():
        print('Loaded GOOGLE_CLIENT_ID=', GOOGLE_CLIENT_ID)
    app.run(host='127.0.0.1', port=5000, debug=True)
