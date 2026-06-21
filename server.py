#!/usr/bin/env python3
"""电脑配置需求问卷调查 - Flask 后端服务"""

import os
import json
import csv
import io
import sqlite3
from datetime import datetime, timedelta
from flask import Flask, request, jsonify, send_from_directory, Response

app = Flask(__name__, static_folder='public', static_url_path='')
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, 'data')
os.makedirs(DATA_DIR, exist_ok=True)
DB_PATH = os.path.join(DATA_DIR, 'survey.db')


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    conn.execute('''
        CREATE TABLE IF NOT EXISTS responses (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            q1_usage   TEXT NOT NULL,
            q2_ram     TEXT NOT NULL,
            q3_budget  TEXT NOT NULL,
            created_at DATETIME DEFAULT (datetime('now','localtime'))
        )
    ''')
    conn.commit()
    conn.close()


# ---------- 静态页面 ----------

@app.route('/')
def index():
    return send_from_directory('public', 'index.html')


@app.route('/admin')
def admin():
    return send_from_directory('public', 'admin.html')


# ---------- API：提交问卷 ----------

@app.route('/api/submit', methods=['POST'])
def submit():
    data = request.get_json()
    q1 = data.get('q1', '').strip()
    q2 = data.get('q2', '').strip()
    q3 = data.get('q3', '').strip()
    if not q1 or not q2 or not q3:
        return jsonify({'error': '请回答所有问题'}), 400

    conn = get_db()
    cursor = conn.execute(
        'INSERT INTO responses (q1_usage, q2_ram, q3_budget) VALUES (?, ?, ?)',
        (q1, q2, q3)
    )
    conn.commit()
    new_id = cursor.lastrowid
    conn.close()
    return jsonify({'success': True, 'id': new_id})


# ---------- API：统计数据 ----------

@app.route('/api/stats')
def stats():
    conn = get_db()
    total = conn.execute('SELECT COUNT(*) as cnt FROM responses').fetchone()['cnt']

    q1_stats = [dict(r) for r in conn.execute(
        'SELECT q1_usage as label, COUNT(*) as count FROM responses GROUP BY q1_usage ORDER BY count DESC'
    ).fetchall()]

    q2_stats = [dict(r) for r in conn.execute(
        'SELECT q2_ram as label, COUNT(*) as count FROM responses GROUP BY q2_ram ORDER BY count DESC'
    ).fetchall()]

    q3_stats = [dict(r) for r in conn.execute(
        'SELECT q3_budget as label, COUNT(*) as count FROM responses GROUP BY q3_budget ORDER BY count DESC'
    ).fetchall()]

    trend = [dict(r) for r in conn.execute(
        "SELECT DATE(created_at) as date, COUNT(*) as count FROM responses "
        "WHERE created_at >= datetime('now','-7 days','localtime') "
        "GROUP BY DATE(created_at) ORDER BY date"
    ).fetchall()]

    recent = [dict(r) for r in conn.execute(
        'SELECT id, q1_usage, q2_ram, q3_budget, created_at FROM responses ORDER BY id DESC LIMIT 10'
    ).fetchall()]

    conn.close()
    return jsonify({
        'total': total,
        'q1': q1_stats,
        'q2': q2_stats,
        'q3': q3_stats,
        'trend': trend,
        'recent': recent
    })


# ---------- API：导出 CSV ----------

@app.route('/api/export')
def export_csv():
    conn = get_db()
    rows = conn.execute(
        'SELECT id, q1_usage, q2_ram, q3_budget, created_at FROM responses ORDER BY id'
    ).fetchall()
    conn.close()

    output = io.StringIO()
    output.write('\ufeff')  # BOM for Excel
    writer = csv.writer(output)
    writer.writerow(['编号', '主要用途', '内存要求', '预算范围', '提交时间'])
    for r in rows:
        writer.writerow([r['id'], r['q1_usage'], r['q2_ram'], r['q3_budget'], r['created_at']])

    return Response(
        output.getvalue(),
        mimetype='text/csv; charset=utf-8',
        headers={'Content-Disposition': 'attachment; filename=survey-results.csv'}
    )


# ---------- 初始化数据库 ----------
init_db()

# ---------- 启动 ----------

if __name__ == '__main__':
    import socket

    port = int(os.environ.get('PORT', 3200))

    def get_local_ips():
        ips = []
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(('8.8.8.8', 80))
            ips.append(s.getsockname()[0])
            s.close()
        except Exception:
            pass
        return ips

    print(f'\n✅ 问卷调查服务已启动！\n')
    print(f'  📋 问卷地址:  http://localhost:{port}')
    print(f'  📊 统计后台:  http://localhost:{port}/admin')
    local_ips = get_local_ips()
    if local_ips:
        print(f'\n  📱 局域网访问（可分享给同事）:')
        for ip in local_ips:
            print(f'     问卷: http://{ip}:{port}')
            print(f'     后台: http://{ip}:{port}/admin')
    print(f'\n  按 Ctrl+C 停止服务\n')

    app.run(host='0.0.0.0', port=port, debug=False)
