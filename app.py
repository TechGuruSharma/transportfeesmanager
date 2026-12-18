import json
import os
import secrets
import sqlite3
import time
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS
from werkzeug.security import check_password_hash, generate_password_hash

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = Path(os.environ.get('DB_PATH', BASE_DIR / 'school_transport.db'))
SCHEMA_PATH = BASE_DIR / 'schema.sql'
STATIC_DIR = BASE_DIR / 'static'

DATABASE_URL = (os.environ.get('DATABASE_URL') or '').strip()
if DATABASE_URL.startswith('postgres://'):
    DATABASE_URL = DATABASE_URL.replace('postgres://', 'postgresql://', 1)

USE_POSTGRES = bool(DATABASE_URL)
if USE_POSTGRES:
    import psycopg2
    import psycopg2.extras

app = Flask(__name__, static_folder=str(STATIC_DIR))
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', secrets.token_hex(32))
CORS(app, resources={r"/api/*": {"origins": "*"}})


def get_conn():
    if USE_POSTGRES:
        return psycopg2.connect(DATABASE_URL, cursor_factory=psycopg2.extras.RealDictCursor)
    conn = sqlite3.connect(str(DB_PATH), timeout=20, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA busy_timeout = 15000')
    conn.execute('PRAGMA journal_mode = WAL')
    conn.execute('PRAGMA foreign_keys = ON')
    return conn


def q(sql):
    """Convert SQLite '?' placeholders to PostgreSQL '%s' when USE_POSTGRES is True."""
    return sql.replace('?', '%s') if USE_POSTGRES else sql


def fetchall(conn, sql, params=()):
    cur = conn.cursor()
    cur.execute(q(sql), params)
    return cur.fetchall()


def fetchone(conn, sql, params=()):
    cur = conn.cursor()
    cur.execute(q(sql), params)
    return cur.fetchone()


def execute(conn, sql, params=()):
    cur = conn.cursor()
    cur.execute(q(sql), params)
    return cur


def upsert_setting(conn, key, value):
    execute(
        conn,
        'INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value',
        (key, str(value))
    )


def init_db():
    conn = get_conn()
    try:
        if USE_POSTGRES:
            cur = conn.cursor()
            cur.execute('''
                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS users (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    username TEXT UNIQUE NOT NULL,
                    pin_hash TEXT NOT NULL,
                    role TEXT NOT NULL,
                    active INTEGER NOT NULL DEFAULT 1,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE IF NOT EXISTS vehicles (
                    id TEXT PRIMARY KEY,
                    session TEXT NOT NULL DEFAULT '2026-27',
                    code TEXT NOT NULL,
                    reg_no TEXT NOT NULL,
                    route TEXT NOT NULL,
                    driver TEXT NOT NULL,
                    phone TEXT DEFAULT '',
                    helper TEXT DEFAULT '',
                    capacity INTEGER NOT NULL DEFAULT 35,
                    stations_json TEXT NOT NULL DEFAULT '[]',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE IF NOT EXISTS students (
                    id TEXT PRIMARY KEY,
                    session TEXT NOT NULL DEFAULT '2026-27',
                    admission_no TEXT NOT NULL,
                    name TEXT NOT NULL,
                    father_name TEXT DEFAULT '',
                    phone TEXT DEFAULT '',
                    class_name TEXT NOT NULL,
                    bus_id TEXT,
                    station TEXT NOT NULL,
                    monthly_fee DOUBLE PRECISION NOT NULL DEFAULT 0,
                    route_type TEXT DEFAULT 'आना-जाना',
                    joining_date TEXT DEFAULT '',
                    active INTEGER NOT NULL DEFAULT 1,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE IF NOT EXISTS payments (
                    id TEXT PRIMARY KEY,
                    session TEXT NOT NULL DEFAULT '2026-27',
                    receipt_no TEXT UNIQUE NOT NULL,
                    student_id TEXT,
                    month TEXT NOT NULL,
                    amount DOUBLE PRECISION NOT NULL,
                    date TEXT NOT NULL,
                    mode TEXT NOT NULL,
                    remarks TEXT DEFAULT '',
                    collected_by TEXT NOT NULL,
                    collected_by_id TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            ''')
        else:
            DB_PATH.parent.mkdir(parents=True, exist_ok=True)
            conn.executescript(SCHEMA_PATH.read_text(encoding='utf-8'))
            for tbl, col, defn in [
                ('vehicles', 'session', "TEXT NOT NULL DEFAULT '2026-27'"),
                ('students', 'session', "TEXT NOT NULL DEFAULT '2026-27'"),
                ('payments', 'session', "TEXT NOT NULL DEFAULT '2026-27'"),
                ('students', 'joining_date', "TEXT DEFAULT ''"),
            ]:
                cols = [r['name'] for r in conn.execute(f'PRAGMA table_info({tbl})').fetchall()]
                if col not in cols:
                    conn.execute(f'ALTER TABLE {tbl} ADD COLUMN {col} {defn}')

        # Ensure developer super admin exists
        dev_chk = fetchone(conn, "SELECT id FROM users WHERE username = ?", ('developer',))
        if not dev_chk:
            execute(
                conn,
                "INSERT INTO users (id, name, username, pin_hash, role, active) VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT (id) DO NOTHING",
                ('u0', 'Developer Super Admin', 'developer', generate_password_hash('9999'), 'developer', 1)
            )

        cnt_row = fetchone(conn, 'SELECT COUNT(*) AS cnt FROM users')
        if cnt_row['cnt'] <= 1:
            seed_settings = {
                'schoolName': 'सरस्वती विद्या मंदिर सीनियर सेकेंडरी स्कूल',
                'schoolNameHi': 'सरस्वती विद्या मंदिर सीनियर सेकेंडरी स्कूल',
                'schoolNameEn': 'Saraswati Vidya Mandir Sr. Sec. School',
                'schoolAddress': 'गोमती नगर विस्तार, लखनऊ, उत्तर प्रदेश',
                'schoolAddressHi': 'गोमती नगर विस्तार, लखनऊ, उत्तर प्रदेश',
                'schoolAddressEn': 'Gomti Nagar Extension, Lucknow, Uttar Pradesh',
                'schoolPhone': '9839012345',
                'schoolLogo': '',
                'session': '2026-27',
                'sessions': json.dumps(['2025-26', '2026-27', '2027-28']),
                'receiptCounter': '1028',
                'devBrandTagline': 'Powered by',
                'devBrandName': 'School Transport Systems',
                'devBrandPhone': '',
                'devBrandUrl': '',
                'devBrandShow': 'true',
            }
            for k, v in seed_settings.items():
                execute(
                    conn,
                    'INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT (key) DO NOTHING',
                    (k, v)
                )

            for row in [
                ('u1', 'अमित शर्मा', 'admin', generate_password_hash('1234'), 'admin', 1),
                ('u2', 'प्रिया वर्मा', 'operator', generate_password_hash('1234'), 'operator', 1),
                ('u3', 'राजेश सिंह', 'incharge', generate_password_hash('1234'), 'viewer', 1),
            ]:
                execute(
                    conn,
                    'INSERT INTO users (id, name, username, pin_hash, role, active) VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT (id) DO NOTHING',
                    row
                )

            v_cnt = fetchone(conn, 'SELECT COUNT(*) AS cnt FROM vehicles')['cnt']
            if v_cnt == 0:
                vehicles = [
                    ('v1', '2026-27', 'बस 01', 'UP-32-BN-1042', 'गोमती नगर - हजरतगंज', 'रामेश्वर यादव', '9415011223', 'सुरेश कुमार', 40, json.dumps(['गोमती नगर', 'पत्रकारपुरम', 'पॉलिटेक्निक', 'हजरतगंज'], ensure_ascii=False)),
                    ('v2', '2026-27', 'बस 02', 'UP-32-BN-2085', 'इंदिरा नगर - कपूरथला', 'महेश तिवारी', '9415022334', 'दीपक पाल', 36, json.dumps(['इंदिरा नगर', 'मुंशी पुलिया', 'विकास नगर', 'कपूरथला'], ensure_ascii=False)),
                    ('v3', '2026-27', 'बस 03', 'UP-32-BN-3118', 'आलमबाग - चारबाग', 'विजय प्रकाश', '9415033445', 'राजू वर्मा', 32, json.dumps(['आलमबाग', 'कृष्णानगर', 'सिंगार नगर', 'चारबाग'], ensure_ascii=False)),
                    ('v4', '2026-27', 'वैन 04', 'UP-32-CT-4410', 'जानकीपुरम - अलीगंज', 'संजय मिश्रा', '9415044556', 'पवन कुमार', 18, json.dumps(['जानकीपुरम', 'सीतापुर रोड', 'अलीगंज'], ensure_ascii=False)),
                ]
                for row in vehicles:
                    execute(conn, 'INSERT INTO vehicles (id, session, code, reg_no, route, driver, phone, helper, capacity, stations_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)', row)

                students = [
                    ('s1', '2026-27', 'ADM-101', 'आरव गुप्ता', 'विनोद गुप्ता', '9839100101', '8-A', 'v1', 'गोमती नगर', 1200, 'आना-जाना', '2026-04-01', 1),
                    ('s2', '2026-27', 'ADM-102', 'अनन्या मिश्रा', 'राकेश मिश्रा', '9839100102', '6-B', 'v1', 'पत्रकारपुरम', 1100, 'आना-जाना', '2026-04-03', 1),
                    ('s3', '2026-27', 'ADM-103', 'कबीर सिंह', 'धर्मेंद्र सिंह', '9839100103', '9-A', 'v1', 'पॉलिटेक्निक', 1000, 'आना-जाना', '2026-04-05', 1),
                    ('s4', '2026-27', 'ADM-104', 'काव्या पांडेय', 'संजीव पांडेय', '9839100104', '5-A', 'v1', 'हजरतगंज', 900, 'आना-जाना', '2026-04-10', 1),
                    ('s5', '2026-27', 'ADM-105', 'विहान वर्मा', 'अशोक वर्मा', '9839100105', '7-A', 'v2', 'इंदिरा नगर', 1200, 'आना-जाना', '2026-04-12', 1),
                    ('s6', '2026-27', 'ADM-106', 'सानवी शुक्ला', 'प्रदीप शुक्ला', '9839100106', '4-B', 'v2', 'मुंशी पुलिया', 1100, 'आना-जाना', '2026-04-15', 1),
                    ('s7', '2026-27', 'ADM-107', 'आदित्य तिवारी', 'मनोज तिवारी', '9839100107', '10-A', 'v2', 'विकास नगर', 1000, 'आना-जाना', '2026-04-18', 1),
                    ('s8', '2026-27', 'ADM-108', 'दीया श्रीवास्तव', 'अजय श्रीवास्तव', '9839100108', '3-A', 'v2', 'कपूरथला', 950, 'आना-जाना', '2026-04-20', 1),
                    ('s9', '2026-27', 'ADM-109', 'रोहन यादव', 'सुनील यादव', '9839100109', '8-B', 'v3', 'आलमबाग', 1300, 'आना-जाना', '2026-04-22', 1),
                    ('s10', '2026-27', 'ADM-110', 'इशिता राय', 'पंकज राय', '9839100110', '6-A', 'v3', 'कृष्णानगर', 1250, 'आना-जाना', '2026-04-25', 1),
                    ('s11', '2026-27', 'ADM-111', 'अर्जुन मौर्य', 'राम प्रकाश', '9839100111', '7-B', 'v3', 'सिंगार नगर', 1100, 'आना-जाना', '2026-05-01', 1),
                    ('s12', '2026-27', 'ADM-112', 'मीरा जोशी', 'हरीश जोशी', '9839100112', '5-B', 'v3', 'चारबाग', 1000, 'एक तरफ', '2026-05-03', 1),
                    ('s13', '2026-27', 'ADM-113', 'रेयांश दुबे', 'आशीष दुबे', '9839100113', '2-A', 'v4', 'जानकीपुरम', 1150, 'आना-जाना', '2026-05-05', 1),
                    ('s14', '2026-27', 'ADM-114', 'नैना अग्रवाल', 'रोहित अग्रवाल', '9839100114', '1-A', 'v4', 'सीतापुर रोड', 1000, 'आना-जाना', '2026-05-10', 1),
                    ('s15', '2026-27', 'ADM-115', 'यश चौहान', 'वीरेंद्र चौहान', '9839100115', '4-A', 'v4', 'अलीगंज', 900, 'आना-जाना', '2026-05-12', 1),
                    ('s16', '2026-27', 'ADM-116', 'प्रिशा सक्सेना', 'निखिल सक्सेना', '9839100116', '9-B', 'v1', 'गोमती नगर', 1200, 'आना-जाना', '2026-05-15', 1),
                ]
                for row in students:
                    execute(conn, 'INSERT INTO students (id, session, admission_no, name, father_name, phone, class_name, bus_id, station, monthly_fee, route_type, joining_date, active) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)', row)

                payments = [
                    ('p19', '2026-27', 'REC-2026-1019', 's1', '2026-12', 1200, '2026-12-03', 'UPI', '', 'अमित शर्मा', 'u1'),
                    ('p20', '2026-27', 'REC-2026-1020', 's2', '2026-12', 1100, '2026-12-05', 'नकद', '', 'प्रिया वर्मा', 'u2'),
                    ('p21', '2026-27', 'REC-2026-1021', 's5', '2026-12', 1200, '2026-12-07', 'UPI', '', 'प्रिया वर्मा', 'u2'),
                    ('p22', '2026-27', 'REC-2026-1022', 's6', '2026-12', 600, '2026-12-10', 'नकद', 'आंशिक भुगतान', 'अमित शर्मा', 'u1'),
                    ('p23', '2026-27', 'REC-2026-1023', 's9', '2026-12', 1300, '2026-12-12', 'बैंक ट्रांसफर', 'UTR-45109', 'अमित शर्मा', 'u1'),
                    ('p24', '2026-27', 'REC-2026-1024', 's10', '2026-12', 1250, '2026-12-15', 'UPI', '', 'प्रिया वर्मा', 'u2'),
                    ('p25', '2026-27', 'REC-2026-1025', 's13', '2026-12', 1150, '2026-12-17', 'UPI', '', 'अमित शर्मा', 'u1'),
                    ('p26', '2026-27', 'REC-2026-1026', 's14', '2026-12', 1000, '2026-12-17', 'नकद', '', 'प्रिया वर्मा', 'u2'),
                    ('p27', '2026-27', 'REC-2026-1027', 's16', '2026-12', 1200, '2026-12-17', 'UPI', '', 'अमित शर्मा', 'u1'),
                ]
                for row in payments:
                    execute(conn, 'INSERT INTO payments (id, session, receipt_no, student_id, month, amount, date, mode, remarks, collected_by, collected_by_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)', row)

        conn.commit()
    finally:
        conn.close()


def serialize_state(conn):
    settings_map = {r['key']: r['value'] for r in fetchall(conn, 'SELECT key, value FROM settings')}
    try:
        sessions_list = json.loads(settings_map.get('sessions', '["2025-26","2026-27","2027-28"]'))
        if not isinstance(sessions_list, list) or not sessions_list:
            sessions_list = ['2025-26', '2026-27', '2027-28']
    except Exception:
        sessions_list = ['2025-26', '2026-27', '2027-28']

    users = [
        {
            'id': r['id'],
            'name': r['name'],
            'username': r['username'],
            'pin': '••••',
            'role': r['role'],
            'active': bool(r['active']),
        }
        for r in fetchall(conn, 'SELECT id, name, username, role, active FROM users ORDER BY id')
    ]

    vehicles = [
        {
            'id': r['id'],
            'session': r.get('session') or '2026-27' if isinstance(r, dict) else (r['session'] or '2026-27'),
            'code': r['code'],
            'regNo': r['reg_no'],
            'route': r['route'],
            'driver': r['driver'],
            'phone': r['phone'] or '',
            'helper': r['helper'] or '',
            'capacity': int(r['capacity']),
            'stations': json.loads(r['stations_json'] or '[]'),
        }
        for r in fetchall(conn, 'SELECT * FROM vehicles ORDER BY code')
    ]

    students = [
        {
            'id': r['id'],
            'session': r['session'] or '2026-27',
            'admissionNo': r['admission_no'],
            'name': r['name'],
            'fatherName': r['father_name'] or '',
            'phone': r['phone'] or '',
            'className': r['class_name'],
            'busId': r['bus_id'],
            'station': r['station'],
            'monthlyFee': float(r['monthly_fee']),
            'routeType': r['route_type'] or 'आना-जाना',
            'joiningDate': r['joining_date'] or '',
            'active': bool(r['active']),
        }
        for r in fetchall(conn, 'SELECT * FROM students ORDER BY name')
    ]

    payments = [
        {
            'id': r['id'],
            'session': r['session'] or '2026-27',
            'receiptNo': r['receipt_no'],
            'studentId': r['student_id'],
            'month': r['month'],
            'amount': float(r['amount']),
            'date': r['date'],
            'mode': r['mode'],
            'remarks': r['remarks'] or '',
            'collectedBy': r['collected_by'],
            'collectedById': r['collected_by_id'],
        }
        for r in fetchall(conn, 'SELECT * FROM payments ORDER BY date DESC, receipt_no DESC')
    ]

    return {
        'settings': {
            'schoolName': settings_map.get('schoolName', 'स्कूल'),
            'schoolNameHi': settings_map.get('schoolNameHi', settings_map.get('schoolName', 'स्कूल')),
            'schoolNameEn': settings_map.get('schoolNameEn', settings_map.get('schoolName', 'School')),
            'schoolAddress': settings_map.get('schoolAddress', ''),
            'schoolAddressHi': settings_map.get('schoolAddressHi', settings_map.get('schoolAddress', '')),
            'schoolAddressEn': settings_map.get('schoolAddressEn', settings_map.get('schoolAddress', '')),
            'schoolPhone': settings_map.get('schoolPhone', ''),
            'schoolLogo': settings_map.get('schoolLogo', ''),
            'session': settings_map.get('session', '2026-27'),
            'sessions': sessions_list,
            'devBrandTagline': settings_map.get('devBrandTagline', 'Powered by'),
            'devBrandName': settings_map.get('devBrandName', 'School Transport Systems'),
            'devBrandPhone': settings_map.get('devBrandPhone', ''),
            'devBrandUrl': settings_map.get('devBrandUrl', ''),
            'devBrandShow': settings_map.get('devBrandShow', 'true') == 'true',
        },
        'users': users,
        'vehicles': vehicles,
        'students': students,
        'payments': payments,
        'receiptCounter': int(settings_map.get('receiptCounter', '1001')),
    }


@app.route('/api/health', methods=['GET'])
def health():
    try:
        conn = get_conn()
        cnt = fetchone(conn, 'SELECT COUNT(*) AS c FROM students')['c']
        conn.close()
        return jsonify({
            'status': 'ok',
            'database': 'postgresql' if USE_POSTGRES else 'sqlite',
            'permanent': USE_POSTGRES,
            'students': cnt
        })
    except Exception as exc:
        return jsonify({'status': 'error', 'error': str(exc)}), 500


@app.route('/api/login', methods=['POST'])
def login():
    data = request.get_json(force=True) or {}
    username = str(data.get('username', '')).strip().lower()
    pin = str(data.get('pin', '')).strip()
    conn = get_conn()
    try:
        u = fetchone(conn, 'SELECT id, name, username, pin_hash, role, active FROM users WHERE LOWER(username) = ?', (username,))
        if not u or not u['active'] or not check_password_hash(u['pin_hash'], pin):
            return jsonify({'error': 'गलत यूजर आईडी या पिन'}), 401
        return jsonify({'user': {'id': u['id'], 'name': u['name'], 'username': u['username'], 'role': u['role'], 'active': bool(u['active'])}})
    finally:
        conn.close()


@app.route('/api/state', methods=['GET'])
def get_state():
    conn = get_conn()
    try:
        return jsonify(serialize_state(conn))
    except Exception as exc:
        return jsonify({'error': str(exc)}), 500
    finally:
        conn.close()


@app.route('/api/sync', methods=['POST'])
def sync_full_state():
    data = request.get_json(force=True) or {}
    conn = get_conn()
    try:
        if not USE_POSTGRES:
            conn.execute('PRAGMA foreign_keys = OFF')

        settings = data.get('settings') or {}
        for k in ('schoolName', 'schoolNameHi', 'schoolNameEn', 'schoolAddress', 'schoolAddressHi', 'schoolAddressEn', 'schoolPhone', 'schoolLogo', 'session', 'devBrandTagline', 'devBrandName', 'devBrandPhone', 'devBrandUrl', 'devBrandShow'):
            if k in settings:
                val = str(settings[k]).lower() if k == 'devBrandShow' and isinstance(settings[k], bool) else str(settings[k])
                upsert_setting(conn, k, val)
        if isinstance(settings.get('sessions'), list):
            upsert_setting(conn, 'sessions', json.dumps(settings['sessions']))
        if 'receiptCounter' in data:
            upsert_setting(conn, 'receiptCounter', str(int(data['receiptCounter'])))

        if isinstance(data.get('vehicles'), list):
            execute(conn, 'DELETE FROM vehicles')
            for v in data['vehicles']:
                execute(
                    conn,
                    'INSERT INTO vehicles (id, session, code, reg_no, route, driver, phone, helper, capacity, stations_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
                    (v['id'], v.get('session', '2026-27'), v['code'], v['regNo'], v['route'], v['driver'], v.get('phone', ''), v.get('helper', ''), int(v.get('capacity', 35)), json.dumps(v.get('stations', []), ensure_ascii=False))
                )

        if isinstance(data.get('students'), list):
            execute(conn, 'DELETE FROM students')
            for s in data['students']:
                execute(
                    conn,
                    'INSERT INTO students (id, session, admission_no, name, father_name, phone, class_name, bus_id, station, monthly_fee, route_type, joining_date, active) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
                    (s['id'], s.get('session', '2026-27'), s.get('admissionNo', s['id']), s['name'], s.get('fatherName', ''), s.get('phone', ''), s.get('className', ''), s.get('busId'), s.get('station', ''), float(s.get('monthlyFee', 0)), s.get('routeType', 'आना-जाना'), s.get('joiningDate', ''), 1 if s.get('active', True) else 0)
                )

        if isinstance(data.get('payments'), list):
            execute(conn, 'DELETE FROM payments')
            for p in data['payments']:
                execute(
                    conn,
                    'INSERT INTO payments (id, session, receipt_no, student_id, month, amount, date, mode, remarks, collected_by, collected_by_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
                    (p['id'], p.get('session', '2026-27'), p['receiptNo'], p.get('studentId'), p['month'], float(p['amount']), p['date'], p['mode'], p.get('remarks', ''), p.get('collectedBy', 'एडमिन'), p.get('collectedById'))
                )

        if not USE_POSTGRES:
            conn.execute('PRAGMA foreign_keys = ON')
        conn.commit()
        return jsonify({'status': 'synced', 'database': 'postgresql' if USE_POSTGRES else 'sqlite', 'state': serialize_state(conn)})
    except Exception as exc:
        conn.rollback()
        return jsonify({'error': str(exc)}), 400
    finally:
        conn.close()


@app.route('/', defaults={'path': ''})
@app.route('/<path:path>')
def serve_frontend(path):
    target = STATIC_DIR / path
    if path and target.exists() and target.is_file():
        return send_from_directory(str(STATIC_DIR), path)
    return send_from_directory(str(STATIC_DIR), 'index.html')


try:
    init_db()
except Exception as e:
    print('DB init warning:', e)

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=False)
