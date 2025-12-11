import os
import time
import datetime
import mysql.connector
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
import jwt
from werkzeug.security import generate_password_hash, check_password_hash

# App config
app = Flask(__name__, static_folder='static', static_url_path='')
CORS(app)

SECRET_KEY = os.environ.get('JWT_SECRET', 'rahasia_local_123')
DB_HOST = os.environ.get('DB_HOST', 'db')
DB_USER = os.environ.get('DB_USER', 'root')
DB_PASS = os.environ.get('DB_PASS', '')
DB_NAME = os.environ.get('DB_NAME', 'cuti_db')
DB_PORT = int(os.environ.get('DB_PORT', 3306))

def get_db_conn():
    return mysql.connector.connect(
        host=DB_HOST, port=DB_PORT, user=DB_USER, password=DB_PASS, database=DB_NAME
    )

def init_db(retries=12, delay=3):
    # wait for mysql
    for i in range(retries):
        try:
            conn = mysql.connector.connect(host=DB_HOST, port=DB_PORT, user=DB_USER, password=DB_PASS)
            conn.autocommit = True
            cur = conn.cursor()
            cur.execute(f"CREATE DATABASE IF NOT EXISTS {DB_NAME} CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;")
            cur.close(); conn.close()
            break
        except Exception as e:
            print("DB not ready:", e)
            time.sleep(delay)
    else:
        raise RuntimeError("Cannot connect to DB")

    conn = get_db_conn()
    cur = conn.cursor()
    # create tables if not exist (safe)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS users (
      id INT AUTO_INCREMENT PRIMARY KEY,
      nama VARCHAR(100),
      username VARCHAR(100) NOT NULL UNIQUE,
      password VARCHAR(255) NOT NULL,
      role ENUM('user','manager','admin') NOT NULL,
      created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    """)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS cuti (
      id INT AUTO_INCREMENT PRIMARY KEY,
      user_id INT,
      tanggal_mulai DATE,
      tanggal_selesai DATE,
      alasan TEXT,
      status ENUM('pending','approved','rejected') DEFAULT 'pending',
      manager_id INT,
      created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    """)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS attendance (
      id INT AUTO_INCREMENT PRIMARY KEY,
      user_id INT,
      tanggal DATE,
      check_in TIME,
      check_out TIME,
      note TEXT,
      created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    """)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS logs (
      id INT AUTO_INCREMENT PRIMARY KEY,
      user_id INT,
      username VARCHAR(100),
      action TEXT,
      created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    """)
    # seed default accounts if empty
    cur.execute("SELECT COUNT(*) FROM users")
    cnt = cur.fetchone()[0]
    if cnt == 0:
        cur.execute(
            "INSERT INTO users (nama, username, password, role) VALUES (%s,%s,%s,%s)",
            ('Administrator', 'admin', generate_password_hash('admin123'), 'admin')
        )
        cur.execute(
            "INSERT INTO users (nama, username, password, role) VALUES (%s,%s,%s,%s)",
            ('Manager One', 'manager', generate_password_hash('manager123'), 'manager')
        )
        cur.execute(
            "INSERT INTO users (nama, username, password, role) VALUES (%s,%s,%s,%s)",
            ('User One', 'user', generate_password_hash('user123'), 'user')
        )
        conn.commit()
    cur.close(); conn.close()

def write_log(user_id, username, action):
    try:
        conn = get_db_conn()
        cur = conn.cursor()
        cur.execute("INSERT INTO logs (user_id, username, action) VALUES (%s,%s,%s)", (user_id, username, action))
        conn.commit()
        cur.close(); conn.close()
    except Exception as e:
        print("log error:", e)

def token_required(roles=None):
    def decorator(f):
        def wrapper(*args, **kwargs):
            auth = request.headers.get('Authorization', None)
            if not auth:
                return jsonify({'error':'Missing Authorization header'}), 401
            parts = auth.split()
            if len(parts) != 2 or parts[0].lower() != 'bearer':
                return jsonify({'error':'Invalid Authorization header'}), 401
            token = parts[1]
            try:
                payload = jwt.decode(token, SECRET_KEY, algorithms=['HS256'])
            except jwt.ExpiredSignatureError:
                return jsonify({'error':'Token expired'}), 401
            except Exception:
                return jsonify({'error':'Invalid token'}), 401

            if roles and payload.get('role') not in roles:
                return jsonify({'error':'Forbidden'}), 403

            request.user = payload
            return f(*args, **kwargs)
        wrapper.__name__ = f.__name__
        return wrapper
    return decorator

# Serve static index/login
@app.route('/')
def root():
    write_log(None, 'guest', 'visit_root')
    return send_from_directory('static', 'index.html')

@app.route('/static/<path:path>')
def static_files(path):
    return send_from_directory('static', path)

# Register (user chooses password & name)
@app.route('/api/register', methods=['POST'])
def api_register():
    data = request.json or {}
    username = data.get('username')
    password = data.get('password')
    nama = data.get('nama', '')
    role = data.get('role', 'user')
    if not username or not password:
        return jsonify({'error':'username & password required'}), 400
    try:
        conn = get_db_conn()
        cur = conn.cursor()
        cur.execute("INSERT INTO users (nama, username, password, role) VALUES (%s,%s,%s,%s)",
                    (nama, username, generate_password_hash(password), role))
        conn.commit()
        user_id = cur.lastrowid
        cur.close(); conn.close()
        write_log(user_id, username, 'register')
        return jsonify({'status':'ok','message':'user created'}), 201
    except mysql.connector.IntegrityError:
        return jsonify({'error':'username already exists'}), 400
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# Login -> returns JWT
@app.route('/api/login', methods=['POST'])
def api_login():
    data = request.json or {}
    username = data.get('username')
    password = data.get('password')
    if not username or not password:
        return jsonify({'error':'username & password required'}), 400
    conn = get_db_conn()
    cur = conn.cursor()
    cur.execute("SELECT id, nama, username, password, role FROM users WHERE username=%s", (username,))
    row = cur.fetchone()
    cur.close(); conn.close()
    if not row:
        return jsonify({'error':'invalid credentials'}), 400
    user_id, nama, user_name, hashed_pw, role = row[0], row[1], row[2], row[3], row[4]
    if not check_password_hash(hashed_pw, password):
        return jsonify({'error':'invalid credentials'}), 400
    payload = {
        'id': user_id,
        'username': user_name,
        'nama': nama,
        'role': role,
        'exp': datetime.datetime.utcnow() + datetime.timedelta(hours=8)
    }
    token = jwt.encode(payload, SECRET_KEY, algorithm='HS256')
    write_log(user_id, user_name, 'login')
    return jsonify({'token': token, 'role': role})

# Apply cuti (user)
@app.route('/api/cuti/apply', methods=['POST'])
@token_required(roles=['user'])
def api_apply_cuti():
    data = request.json or {}
    mulai = data.get('mulai')
    selesai = data.get('selesai')
    alasan = data.get('alasan', '')
    user = request.user
    conn = get_db_conn(); cur = conn.cursor()
    cur.execute("INSERT INTO cuti (user_id, tanggal_mulai, tanggal_selesai, alasan) VALUES (%s,%s,%s,%s)",
                (user['id'], mulai, selesai, alasan))
    conn.commit(); cur.close(); conn.close()
    write_log(user['id'], user['username'], f'apply_cuti | {mulai} -> {selesai}')
    return jsonify({'status':'ok','message':'pengajuan cuti diterima'})

# List own cuti (user)
@app.route('/api/cuti/my', methods=['GET'])
@token_required(roles=['user'])
def api_cuti_my():
    user = request.user
    conn = get_db_conn(); cur = conn.cursor()
    cur.execute("SELECT id, tanggal_mulai, tanggal_selesai, alasan, status FROM cuti WHERE user_id=%s ORDER BY created_at DESC", (user['id'],))
    rows = cur.fetchall(); cur.close(); conn.close()
    result = [dict(zip(['id','tanggal_mulai','tanggal_selesai','alasan','status'], r)) for r in rows]
    write_log(user['id'], user['username'], 'view_own_cuti')
    return jsonify(result)

# List all cuti (admin & manager)
@app.route('/api/cuti/all', methods=['GET'])
@token_required(roles=['admin','manager'])
def api_cuti_all():
    conn = get_db_conn(); cur = conn.cursor()
    cur.execute("SELECT c.id, c.user_id, u.username, c.tanggal_mulai, c.tanggal_selesai, c.alasan, c.status FROM cuti c LEFT JOIN users u ON c.user_id = u.id ORDER BY c.created_at DESC")
    rows = cur.fetchall(); cur.close(); conn.close()
    result = [dict(zip(['id','user_id','username','tanggal_mulai','tanggal_selesai','alasan','status'], r)) for r in rows]
    write_log(None, request.user['username'], 'view_all_cuti')
    return jsonify(result)

# Approve / Reject (manager)
@app.route('/api/cuti/approve/<int:cid>', methods=['PUT'])
@token_required(roles=['manager'])
def api_approve(cid):
    user = request.user
    conn = get_db_conn(); cur = conn.cursor()
    cur.execute("UPDATE cuti SET status='approved', manager_id=%s WHERE id=%s", (user['id'], cid))
    conn.commit(); cur.close(); conn.close()
    write_log(user['id'], user['username'], f'approve_cuti|{cid}')
    return jsonify({'status':'ok','message':'cuti disetujui'})

@app.route('/api/cuti/reject/<int:cid>', methods=['PUT'])
@token_required(roles=['manager'])
def api_reject(cid):
    user = request.user
    conn = get_db_conn(); cur = conn.cursor()
    cur.execute("UPDATE cuti SET status='rejected', manager_id=%s WHERE id=%s", (user['id'], cid))
    conn.commit(); cur.close(); conn.close()
    write_log(user['id'], user['username'], f'reject_cuti|{cid}')
    return jsonify({'status':'ok','message':'cuti ditolak'})

# Users listing with role-based visibility
@app.route('/api/users', methods=['GET'])
@token_required(roles=['admin','manager','user'])
def api_users():
    user = request.user
    conn = get_db_conn(); cur = conn.cursor()
    if user['role'] == 'admin':
        cur.execute("SELECT id, nama, username, role, created_at FROM users ORDER BY created_at DESC")
    elif user['role'] == 'manager':
        cur.execute("SELECT id, nama, username, role, created_at FROM users WHERE role='user' ORDER BY created_at DESC")
    else:
        cur.execute("SELECT id, nama, username, role, created_at FROM users WHERE id=%s", (user['id'],))
    rows = cur.fetchall(); cur.close(); conn.close()
    result = [dict(zip(['id','nama','username','role','created_at'], r)) for r in rows]
    write_log(user['id'], user['username'], 'view_users')
    return jsonify(result)

# Attendance
@app.route('/api/attendance/checkin', methods=['POST'])
@token_required(roles=['user','manager','admin'])
def api_checkin():
    user = request.user
    note = (request.json or {}).get('note', '')
    today = datetime.date.today()
    now = datetime.datetime.now().time().replace(microsecond=0)
    conn = get_db_conn(); cur = conn.cursor()
    cur.execute("SELECT id FROM attendance WHERE user_id=%s AND tanggal=%s", (user['id'], today))
    found = cur.fetchone()
    if found:
        cur.execute("UPDATE attendance SET check_in=%s WHERE id=%s", (now, found[0]))
    else:
        cur.execute("INSERT INTO attendance (user_id, tanggal, check_in, note) VALUES (%s,%s,%s,%s)", (user['id'], today, now, note))
    conn.commit(); cur.close(); conn.close()
    write_log(user['id'], user['username'], f'checkin|{today} {now}')
    return jsonify({'status':'ok','message':'check-in recorded'})

@app.route('/api/attendance/checkout', methods=['POST'])
@token_required(roles=['user','manager','admin'])
def api_checkout():
    user = request.user
    today = datetime.date.today()
    now = datetime.datetime.now().time().replace(microsecond=0)
    conn = get_db_conn(); cur = conn.cursor()
    cur.execute("SELECT id FROM attendance WHERE user_id=%s AND tanggal=%s", (user['id'], today))
    found = cur.fetchone()
    if not found:
        cur.close(); conn.close()
        return jsonify({'error':'No check-in for today'}), 400
    cur.execute("UPDATE attendance SET check_out=%s WHERE id=%s", (now, found[0]))
    conn.commit(); cur.close(); conn.close()
    write_log(user['id'], user['username'], f'checkout|{today} {now}')
    return jsonify({'status':'ok','message':'check-out recorded'})

@app.route('/api/attendance', methods=['GET'])
@token_required(roles=['admin','manager','user'])
def api_attendance():
    user = request.user
    conn = get_db_conn(); cur = conn.cursor()
    if user['role'] in ('admin','manager'):
        cur.execute("SELECT a.id, a.user_id, u.username, a.tanggal, a.check_in, a.check_out, a.note FROM attendance a LEFT JOIN users u ON a.user_id=u.id ORDER BY a.tanggal DESC")
        rows = cur.fetchall()
        result = [dict(zip(['id','user_id','username','tanggal','check_in','check_out','note'], r)) for r in rows]
    else:
        cur.execute("SELECT id, user_id, tanggal, check_in, check_out, note FROM attendance WHERE user_id=%s ORDER BY tanggal DESC", (user['id'],))
        rows = cur.fetchall()
        result = [dict(zip(['id','user_id','tanggal','check_in','check_out','note'], r)) for r in rows]
    cur.close(); conn.close()
    write_log(user['id'], user['username'], 'view_attendance')
    return jsonify(result)

# Logs (admin)
@app.route('/api/logs', methods=['GET'])
@token_required(roles=['admin'])
def api_logs():
    conn = get_db_conn(); cur = conn.cursor()
    cur.execute("SELECT id, user_id, username, action, created_at FROM logs ORDER BY created_at DESC LIMIT 1000")
    rows = cur.fetchall(); cur.close(); conn.close()
    result = [dict(zip(['id','user_id','username','action','created_at'], r)) for r in rows]
    write_log(None, request.user['username'], 'view_logs')
    return jsonify(result)

@app.route('/health')
def health():
    return jsonify({'status':'OK'})

if __name__ == '__main__':
    init_db()
    app.run(host='0.0.0.0', port=5000)
