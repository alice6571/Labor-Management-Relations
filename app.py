import sqlite3
from flask import Flask, render_template, request, redirect, url_for, flash
from datetime import datetime

app = Flask(__name__)
app.secret_key = 'labor_management_secret_key'
DATABASE = 'disputes.db'


def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_db() as conn:
        conn.execute('''
            CREATE TABLE IF NOT EXISTS disputes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                case_number TEXT NOT NULL UNIQUE,
                company_name TEXT NOT NULL,
                worker_name TEXT NOT NULL,
                dispute_type TEXT NOT NULL,
                description TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT '受理中',
                filing_date TEXT NOT NULL,
                handler TEXT NOT NULL,
                resolution TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        ''')
        conn.commit()


DISPUTE_TYPES = ['工資爭議', '資遣爭議', '職災補償', '勞動契約', '工時爭議', '性別歧視', '其他']
STATUS_OPTIONS = ['受理中', '調解中', '仲裁中', '已解決', '已結案', '撤回']


@app.route('/')
def index():
    status_filter = request.args.get('status', '')
    search = request.args.get('search', '')
    with get_db() as conn:
        query = 'SELECT * FROM disputes WHERE 1=1'
        params = []
        if status_filter:
            query += ' AND status = ?'
            params.append(status_filter)
        if search:
            query += ' AND (case_number LIKE ? OR company_name LIKE ? OR worker_name LIKE ?)'
            params.extend([f'%{search}%', f'%{search}%', f'%{search}%'])
        query += ' ORDER BY created_at DESC'
        disputes = conn.execute(query, params).fetchall()
    return render_template('index.html', disputes=disputes,
                           status_options=STATUS_OPTIONS,
                           current_status=status_filter,
                           search=search)


@app.route('/add', methods=['GET', 'POST'])
def add():
    if request.method == 'POST':
        today = datetime.now().strftime('%Y-%m-%d')
        now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        case_number = f"LMD-{datetime.now().strftime('%Y%m%d')}-{request.form['case_number_suffix'].zfill(3)}"
        try:
            with get_db() as conn:
                conn.execute('''
                    INSERT INTO disputes
                    (case_number, company_name, worker_name, dispute_type,
                     description, status, filing_date, handler, resolution, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    case_number,
                    request.form['company_name'],
                    request.form['worker_name'],
                    request.form['dispute_type'],
                    request.form['description'],
                    request.form['status'],
                    request.form['filing_date'] or today,
                    request.form['handler'],
                    request.form.get('resolution', ''),
                    now, now
                ))
                conn.commit()
            flash(f'案件 {case_number} 已成功新增！', 'success')
            return redirect(url_for('index'))
        except sqlite3.IntegrityError:
            flash('案件編號重複，請重新輸入。', 'danger')
    today = datetime.now().strftime('%Y-%m-%d')
    return render_template('add.html', dispute_types=DISPUTE_TYPES,
                           status_options=STATUS_OPTIONS, today=today)


@app.route('/view/<int:dispute_id>')
def view(dispute_id):
    with get_db() as conn:
        dispute = conn.execute('SELECT * FROM disputes WHERE id = ?', (dispute_id,)).fetchone()
    if not dispute:
        flash('找不到該案件。', 'danger')
        return redirect(url_for('index'))
    return render_template('view.html', dispute=dispute)


@app.route('/edit/<int:dispute_id>', methods=['GET', 'POST'])
def edit(dispute_id):
    with get_db() as conn:
        dispute = conn.execute('SELECT * FROM disputes WHERE id = ?', (dispute_id,)).fetchone()
    if not dispute:
        flash('找不到該案件。', 'danger')
        return redirect(url_for('index'))
    if request.method == 'POST':
        now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        with get_db() as conn:
            conn.execute('''
                UPDATE disputes SET
                    company_name = ?, worker_name = ?, dispute_type = ?,
                    description = ?, status = ?, filing_date = ?,
                    handler = ?, resolution = ?, updated_at = ?
                WHERE id = ?
            ''', (
                request.form['company_name'],
                request.form['worker_name'],
                request.form['dispute_type'],
                request.form['description'],
                request.form['status'],
                request.form['filing_date'],
                request.form['handler'],
                request.form.get('resolution', ''),
                now,
                dispute_id
            ))
            conn.commit()
        flash(f'案件 {dispute["case_number"]} 已成功更新！', 'success')
        return redirect(url_for('view', dispute_id=dispute_id))
    return render_template('edit.html', dispute=dispute,
                           dispute_types=DISPUTE_TYPES, status_options=STATUS_OPTIONS)


@app.route('/delete/<int:dispute_id>', methods=['POST'])
def delete(dispute_id):
    with get_db() as conn:
        dispute = conn.execute('SELECT case_number FROM disputes WHERE id = ?', (dispute_id,)).fetchone()
        if dispute:
            conn.execute('DELETE FROM disputes WHERE id = ?', (dispute_id,))
            conn.commit()
            flash(f'案件 {dispute["case_number"]} 已刪除。', 'warning')
        else:
            flash('找不到該案件。', 'danger')
    return redirect(url_for('index'))


if __name__ == '__main__':
    init_db()
    app.run(debug=True, port=5000)
