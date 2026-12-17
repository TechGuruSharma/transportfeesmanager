import json
import os
import secrets
import sqlite3
import time
from functools import wraps
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS
from werkzeug.security import check_password_hash, generate_password_hash

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = Path(os.environ.get('DB_PATH', BASE_DIR / 'school_transport.db'))
SCHEMA_PATH = BASE_DIR / 'schema.sql'
STATIC_DIR = BASE_DIR / 'static'

app = Flask(__name__, static_folder=str(STATIC_DIR))
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', secrets.token_hex(32))
CORS(app, resources={r"/api/*": {"origins": "*"}})


def get_db():
    conn = sqlite3.connect(str(DB_PATH), timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA foreign_keys = ON')
    return conn


def gen_id(prefix):
    return f"{prefix}_{int(time.time() * 1000)}_{secrets.token_hex(3)}"


def init_db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with get_db() as conn:
        conn.executescript(SCHEMA_PATH.read_text(encoding='utf-8'))

        # Seed only if database is empty
        cur = conn.execute('SELECT COUNT(*) AS cnt FROM users')
        if cur.fetchone()['cnt'] == 0:
            seed_settings = {
                'schoolName': 'सरस्वती विद्या मंदिर सीनियर सेकेंडरी स्कूल',
                'schoolAddress': 'गोमती नगर विस्तार, लखनऊ, उत्तर प्रदेश',
                'schoolPhone': '9839012345',
                'session': '2026-27',
                'receiptCounter': '1028'
            }
            conn.executemany(
                'INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)',
                list(seed_settings.items())
            )

            users = [
                ('u1', 'अमित शर्मा', 'admin', generate_password_hash('1234'), 'admin', 1),
                ('u2', 'प्रिया वर्मा', 'operator', generate_password_hash('1234'), 'operator', 1),
                ('u3', 'राजेश सिंह', 'incharge', generate_password_hash('1234'), 'viewer', 1),
            ]
            conn.executemany(
                'INSERT INTO users (id, name, username, pin_hash, role, active) VALUES (?, ?, ?, ?, ?, ?)',
                users
            )

            vehicles = [
                ('v1', 'बस 01', 'UP-32-BN-1042', 'गोमती नगर - हजरतगंज', 'रामेश्वर यादव', '9415011223', 'सुरेश कुमार', 40, json.dumps(['गोमती नगर', 'पत्रकारपुरम', 'पॉलिटेक्निक', 'हजरतगंज'], ensure_ascii=False)),
                ('v2', 'बस 02', 'UP-32-BN-2085', 'इंदिरा नगर - कपूरथला', 'महेश तिवारी', '9415022334', 'दीपक पाल', 36, json.dumps(['इंदिरा नगर', 'मुंशी पुलिया', 'विकास नगर', 'कपूरथला'], ensure_ascii=False)),
                ('v3', 'बस 03', 'UP-32-BN-3118', 'आलमबाग - चारबाग', 'विजय प्रकाश', '9415033445', 'राजू वर्मा', 32, json.dumps(['आलमबाग', 'कृष्णानगर', 'सिंगार नगर', 'चारबाग'], ensure_ascii=False)),
                ('v4', 'वैन 04', 'UP-32-CT-4410', 'जानकीपुरम - अलीगंज', 'संजय मिश्रा', '9415044556', 'पवन कुमार', 18, json.dumps(['जानकीपुरम', 'सीतापुर रोड', 'अलीगंज'], ensure_ascii=False)),
            ]
            conn.executemany(
                'INSERT INTO vehicles (id, code, reg_no, route, driver, phone, helper, capacity, stations_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)',
                vehicles
            )

            students = [
                ('s1', 'ADM-101', 'आरव गुप्ता', 'विनोद गुप्ता', '9839100101', '8-A', 'v1', 'गोमती नगर', 1200, 'आना-जाना', 1),
                ('s2', 'ADM-102', 'अनन्या मिश्रा', 'राकेश मिश्रा', '9839100102', '6-B', 'v1', 'पत्रकारपुरम', 1100, 'आना-जाना', 1),
                ('s3', 'ADM-103', 'कबीर सिंह', 'धर्मेंद्र सिंह', '9839100103', '9-A', 'v1', 'पॉलिटेक्निक', 1000, 'आना-जाना', 1),
                ('s4', 'ADM-104', 'काव्या पांडेय', 'संजीव पांडेय', '9839100104', '5-A', 'v1', 'हजरतगंज', 900, 'आना-जाना', 1),
                ('s5', 'ADM-105', 'विहान वर्मा', 'अशोक वर्मा', '9839100105', '7-A', 'v2', 'इंदिरा नगर', 1200, 'आना-जाना', 1),
                ('s6', 'ADM-106', 'सानवी शुक्ला', 'प्रदीप शुक्ला', '9839100106', '4-B', 'v2', 'मुंशी पुलिया', 1100, 'आना-जाना', 1),
                ('s7', 'ADM-107', 'आदित्य तिवारी', 'मनोज तिवारी', '9839100107', '10-A', 'v2', 'विकास नगर', 1000, 'आना-जाना', 1),
                ('s8', 'ADM-108', 'दीया श्रीवास्तव', 'अजय श्रीवास्तव', '9839100108', '3-A', 'v2', 'कपूरथला', 950, 'आना-जाना', 1),
                ('s9', 'ADM-109', 'रोहन यादव', 'सुनील यादव', '9839100109', '8-B', 'v3', 'आलमबाग', 1300, 'आना-जाना', 1),
                ('s10', 'ADM-110', 'इशिता राय', 'पंकज राय', '9839100110', '6-A', 'v3', 'कृष्णानगर', 1250, 'आना-जाना', 1),
                ('s11', 'ADM-111', 'अर्जुन मौर्य', 'राम प्रकाश', '9839100111', '7-B', 'v3', 'सिंगार नगर', 1100, 'आना-जाना', 1),
                ('s12', 'ADM-112', 'मीरा जोशी', 'हरीश जोशी', '9839100112', '5-B', 'v3', 'चारबाग', 1000, 'एक तरफ', 1),
                ('s13', 'ADM-113', 'रेयांश दुबे', 'आशीष दुबे', '9839100113', '2-A', 'v4', 'जानकीपुरम', 1150, 'आना-जाना', 1),
                ('s14', 'ADM-114', 'नैना अग्रवाल', 'रोहित अग्रवाल', '9839100114', '1-A', 'v4', 'सीतापुर रोड', 1000, 'आना-जाना', 1),
                ('s15', 'ADM-115', 'यश चौहान', 'वीरेंद्र चौहान', '9839100115', '4-A', 'v4', 'अलीगंज', 900, 'आना-जाना', 1),
                ('s16', 'ADM-116', 'प्रिशा सक्सेना', 'निखिल सक्सेना', '9839100116', '9-B', 'v1', 'गोमती नगर', 1200, 'आना-जाना', 1),
            ]
            conn.executemany(
                'INSERT INTO students (id, admission_no, name, father_name, phone, class_name, bus_id, station, monthly_fee, route_type, active) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
                students
            )

            payments = [
                ('p19', 'REC-2026-1019', 's1', '2026-12', 1200, '2026-12-03', 'UPI', '', 'अमित शर्मा', 'u1'),
                ('p20', 'REC-2026-1020', 's2', '2026-12', 1100, '2026-12-05', 'नकद', '', 'प्रिया वर्मा', 'u2'),
                ('p21', 'REC-2026-1021', 's5', '2026-12', 1200, '2026-12-07', 'UPI', '', 'प्रिया वर्मा', 'u2'),
                ('p22', 'REC-2026-1022', 's6', '2026-12', 600, '2026-12-10', 'नकद', 'आंशिक भुगतान', 'अमित शर्मा', 'u1'),
                ('p23', 'REC-2026-1023', 's9', '2026-12', 1300, '2026-12-12', 'बैंक ट्रांसफर', 'UTR-45109', 'अमित शर्मा', 'u1'),
                ('p24', 'REC-2026-1024', 's10', '2026-12', 1250, '2026-12-15', 'UPI', '', 'प्रिया वर्मा', 'u2'),
                ('p25', 'REC-2026-1025', 's13', '2026-12', 1150, '2026-12-17', 'UPI', '', 'अमित शर्मा', 'u1'),
                ('p26', 'REC-2026-1026', 's14', '2026-12', 1000, '2026-12-17', 'नकद', '', 'प्रिया वर्मा', 'u2'),
                ('p27', 'REC-2026-1027', 's16', '2026-12', 1200, '2026-12-17', 'UPI', '', 'अमित शर्मा', 'u1'),
            ]
            conn.executemany(
                'INSERT INTO payments (id, receipt_no, student_id, month, amount, date, mode, remarks, collected_by, collected_by_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
                payments
            )
            conn.commit()


def serialize_state(conn):
    settings_rows = conn.execute('SELECT key, value FROM settings').fetchall()
    settings_map = {r['key']: r['value'] for r in settings_rows}

    users = [
        {
            'id': r['id'],
            'name': r['name'],
            'username': r['username'],
            'pin': '••••',
            'role': r['role'],
            'active': bool(r['active']),
        }
        for r in conn.execute('SELECT id, name, username, role, active FROM users ORDER BY rowid').fetchall()
    ]

    vehicles = [
        {
            'id': r['id'],
            'code': r['code'],
            'regNo': r['reg_no'],
            'route': r['route'],
            'driver': r['driver'],
            'phone': r['phone'] or '',
            'helper': r['helper'] or '',
            'capacity': r['capacity'],
            'stations': json.loads(r['stations_json'] or '[]'),
        }
        for r in conn.execute('SELECT * FROM vehicles ORDER BY code').fetchall()
    ]

    students = [
        {
            'id': r['id'],
            'admissionNo': r['admission_no'],
            'name': r['name'],
            'fatherName': r['father_name'] or '',
            'phone': r['phone'] or '',
            'className': r['class_name'],
            'busId': r['bus_id'],
            'station': r['station'],
            'monthlyFee': r['monthly_fee'],
            'routeType': r['route_type'] or 'आना-जाना',
            'active': bool(r['active']),
        }
        for r in conn.execute('SELECT * FROM students ORDER BY admission_no').fetchall()
    ]

    payments = [
        {
            'id': r['id'],
            'receiptNo': r['receipt_no'],
            'studentId': r['student_id'],
            'month': r['month'],
            'amount': r['amount'],
            'date': r['date'],
            'mode': r['mode'],
            'remarks': r['remarks'] or '',
            'collectedBy': r['collected_by'],
            'collectedById': r['collected_by_id'],
        }
        for r in conn.execute('SELECT * FROM payments ORDER BY date DESC, receipt_no DESC').fetchall()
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
        },
        'users': users,
        'vehicles': vehicles,
        'students': students,
        'payments': payments,
        'receiptCounter': int(settings_map.get('receiptCounter', '1001')),
    }


def require_user(allowed_roles=None):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            user_id = request.headers.get('X-User-Id')
            if not user_id:
                return jsonify({'error': 'लॉगिन आवश्यक है'}), 401
            with get_db() as conn:
                u = conn.execute('SELECT id, name, username, role, active FROM users WHERE id = ?', (user_id,)).fetchone()
                if not u or not u['active']:
                    return jsonify({'error': 'अमान्य या निष्क्रिय यूजर'}), 401
                if allowed_roles and u['role'] not in allowed_roles:
                    return jsonify({'error': 'इस कार्य की अनुमति नहीं है'}), 403
            return fn(*args, **kwargs)
        return wrapper
    return decorator


@app.route('/api/health', methods=['GET'])
def health():
    return jsonify({'status': 'ok', 'database': 'sqlite', 'db_file': DB_PATH.name})


@app.route('/api/login', methods=['POST'])
def login():
    data = request.get_json(force=True) or {}
    username = str(data.get('username', '')).strip().lower()
    pin = str(data.get('pin', '')).strip()
    with get_db() as conn:
        u = conn.execute(
            'SELECT id, name, username, pin_hash, role, active FROM users WHERE LOWER(username) = ?',
            (username,)
        ).fetchone()
        if not u or not u['active'] or not check_password_hash(u['pin_hash'], pin):
            return jsonify({'error': 'गलत यूजर आईडी या पिन'}), 401
        return jsonify({
            'user': {
                'id': u['id'],
                'name': u['name'],
                'username': u['username'],
                'role': u['role'],
                'active': bool(u['active'])
            }
        })


@app.route('/api/state', methods=['GET'])
def get_state():
    with get_db() as conn:
        return jsonify(serialize_state(conn))


@app.route('/api/sync', methods=['POST'])
def sync_full_state():
    """Replace current database records from an authenticated admin/operator snapshot (e.g., backup restore or initial push)."""
    data = request.get_json(force=True) or {}
    with get_db() as conn:
        try:
            settings = data.get('settings') or {}
            for k in ('schoolName', 'schoolNameHi', 'schoolNameEn', 'schoolAddress', 'schoolAddressHi', 'schoolAddressEn', 'schoolPhone', 'schoolLogo', 'session'):
                if k in settings:
                    conn.execute(
                        'INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',
                        (k, str(settings[k]))
                    )
            if 'receiptCounter' in data:
                conn.execute(
                    'INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',
                    ('receiptCounter', str(int(data['receiptCounter'])))
                )

            if isinstance(data.get('vehicles'), list):
                conn.execute('DELETE FROM vehicles')
                for v in data['vehicles']:
                    conn.execute(
                        'INSERT INTO vehicles (id, code, reg_no, route, driver, phone, helper, capacity, stations_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)',
                        (v['id'], v['code'], v['regNo'], v['route'], v['driver'], v.get('phone', ''), v.get('helper', ''), int(v.get('capacity', 35)), json.dumps(v.get('stations', []), ensure_ascii=False))
                    )

            if isinstance(data.get('students'), list):
                conn.execute('DELETE FROM students')
                for s in data['students']:
                    conn.execute(
                        'INSERT INTO students (id, admission_no, name, father_name, phone, class_name, bus_id, station, monthly_fee, route_type, active) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
                        (s['id'], s['admissionNo'], s['name'], s.get('fatherName', ''), s.get('phone', ''), s.get('className', ''), s.get('busId'), s.get('station', ''), float(s.get('monthlyFee', 0)), s.get('routeType', 'आना-जाना'), 1 if s.get('active', True) else 0)
                    )

            if isinstance(data.get('payments'), list):
                conn.execute('DELETE FROM payments')
                for p in data['payments']:
                    conn.execute(
                        'INSERT INTO payments (id, receipt_no, student_id, month, amount, date, mode, remarks, collected_by, collected_by_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
                        (p['id'], p['receiptNo'], p.get('studentId'), p['month'], float(p['amount']), p['date'], p['mode'], p.get('remarks', ''), p.get('collectedBy', 'एडमिन'), p.get('collectedById'))
                    )

            conn.commit()
            return jsonify({'status': 'synced', 'state': serialize_state(conn)})
        except Exception as exc:
            conn.rollback()
            return jsonify({'error': str(exc)}), 400


@app.route('/api/vehicles', methods=['POST'])
@require_user(['admin', 'operator'])
def add_vehicle():
    v = request.get_json(force=True) or {}
    vid = v.get('id') or gen_id('v')
    with get_db() as conn:
        conn.execute(
            'INSERT INTO vehicles (id, code, reg_no, route, driver, phone, helper, capacity, stations_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)',
            (vid, v['code'], v['regNo'], v['route'], v['driver'], v.get('phone', ''), v.get('helper', ''), int(v.get('capacity', 35)), json.dumps(v.get('stations', []), ensure_ascii=False))
        )
        conn.commit()
    return jsonify({'id': vid}), 201


@app.route('/api/students', methods=['POST'])
@require_user(['admin', 'operator'])
def add_student():
    s = request.get_json(force=True) or {}
    sid = s.get('id') or gen_id('s')
    with get_db() as conn:
        conn.execute(
            'INSERT INTO students (id, admission_no, name, father_name, phone, class_name, bus_id, station, monthly_fee, route_type, active) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
            (sid, s['admissionNo'], s['name'], s.get('fatherName', ''), s.get('phone', ''), s.get('className', ''), s.get('busId'), s['station'], float(s.get('monthlyFee', 0)), s.get('routeType', 'आना-जाना'), 1)
        )
        conn.commit()
    return jsonify({'id': sid}), 201


@app.route('/api/payments', methods=['POST'])
@require_user(['admin', 'operator'])
def add_payment():
    p = request.get_json(force=True) or {}
    pid = p.get('id') or gen_id('p')
    with get_db() as conn:
        row = conn.execute("SELECT value FROM settings WHERE key='receiptCounter'").fetchone()
        counter = int(row['value']) if row else 1001
        receipt_no = p.get('receiptNo') or f'REC-2026-{counter}'
        conn.execute(
            'INSERT INTO payments (id, receipt_no, student_id, month, amount, date, mode, remarks, collected_by, collected_by_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
            (pid, receipt_no, p['studentId'], p['month'], float(p['amount']), p['date'], p['mode'], p.get('remarks', ''), p.get('collectedBy', 'एडमिन'), p.get('collectedById'))
        )
        conn.execute(
            "INSERT INTO settings (key, value) VALUES ('receiptCounter', ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (str(counter + 1),)
        )
        conn.commit()
    return jsonify({'id': pid, 'receiptNo': receipt_no}), 201


@app.route('/', defaults={'path': ''})
@app.route('/<path:path>')
def serve_frontend(path):
    target = STATIC_DIR / path
    if path and target.exists() and target.is_file():
        return send_from_directory(str(STATIC_DIR), path)
    return send_from_directory(str(STATIC_DIR), 'index.html')


init_db()

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=False)
