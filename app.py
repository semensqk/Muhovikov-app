"""Веб-приложение для базы данных ресторана «Муховиков».

Одно универсальное приложение на Flask: для каждой из 8 таблиц есть
просмотр списка, добавление, изменение и удаление. Поля внешних ключей
выбираются из выпадающих списков по названию. Если база данных отвергает
запись, приложение показывает сообщение об ошибке и ничего не сохраняет.
"""
import os
import re
from datetime import datetime

import psycopg
from psycopg import sql
from psycopg.rows import dict_row
from dotenv import load_dotenv
from flask import (Flask, abort, flash, redirect,
                   render_template, request, url_for)

from tables import TABLES

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv('SECRET_KEY', 'dev-secret-key')


# ---------------------------------------------------------------- база данных
def connect():
    """Новое подключение к PostgreSQL. Параметры берутся из файла .env."""
    return psycopg.connect(
        host=os.getenv('DB_HOST', 'localhost'),
        port=os.getenv('DB_PORT', '5432'),
        dbname=os.getenv('DB_NAME', 'mukhovikov'),
        user=os.getenv('DB_USER', 'postgres'),
        password=os.getenv('DB_PASSWORD', ''),
        row_factory=dict_row,
        connect_timeout=5,
    )


def query(text, params=None):
    """Выполнить SELECT и вернуть все строки (список словарей)."""
    with connect() as conn:
        return conn.execute(text, params).fetchall()


# ------------------------------------------------------- вспомогательное
@app.context_processor
def inject_tables():
    return {'nav_tables': TABLES}


@app.template_filter('fmt')
def fmt(value):
    """Единый вывод значений в таблицах."""
    if value is None:
        return '-'
    if isinstance(value, datetime):
        return value.strftime('%d.%m.%Y %H:%M')
    return value


def get_table(name):
    table = TABLES.get(name)
    if table is None:
        abort(404)
    return table


def safe_next(url):
    """Разрешаем возвращаться только на страницы этого же сайта."""
    if url and url.startswith('/') and not url.startswith('//'):
        return url
    return None


def to_form_value(value):
    if value is None:
        return ''
    if isinstance(value, datetime):
        return value.strftime('%Y-%m-%dT%H:%M')
    return str(value)


def fk_options(fk):
    """Список (id, подпись) для выпадающего списка внешнего ключа."""
    rows = query(f"SELECT id, {fk['label']} AS label FROM {fk['table']} "
                 f"ORDER BY {fk.get('order', 'id')}")
    return [(r['id'], r['label']) for r in rows]


def build_fields(table, data):
    """Поля формы с текущими значениями и вариантами для списков."""
    fields = []
    for col in table['columns']:
        field = dict(col)
        field['value'] = data.get(col['name'], '')
        if col['kind'] == 'fk':
            field['options'] = fk_options(col['fk'])
        elif col['kind'] == 'choice':
            field['options'] = [(o, o) for o in col['options']]
        fields.append(field)
    return fields


def collect(table, form):
    values = {}
    for col in table['columns']:
        raw = form.get(col['name'], '').strip()
        if raw == '':
            if col.get('omit_if_empty'):
                continue            # сработает DEFAULT или триггер базы
            values[col['name']] = '' if col['kind'] == 'text' else None
        else:
            values[col['name']] = raw
    return values


# ------------------------------------------------------ сообщения об ошибках
DOMAIN_HINTS = {
    'd_title': 'значение не может быть пустым',
    'd_person_name': 'значение не может быть пустым',
    'd_phone': 'неверный формат телефона (пример: +7 900 000-00-01)',
    'd_price': 'цена должна быть больше 0',
    'd_money_nonneg': 'сумма не может быть отрицательной',
    'd_percent': 'процент должен быть от 0 до 100',
    'd_count': 'число должно быть целым и больше 0',
    'd_zone': 'зона может быть только «зал» или «веранда»',
    'd_payment': 'способ оплаты может быть только «наличные» или «карта»',
}


def column_label(table, column_name):
    for col in table['columns']:
        if col['name'] == column_name:
            return col['label']
    return column_name


def explain(error, table, deleting=False):
    """Понятное пользователю объяснение ошибки базы данных."""
    diag = error.diag
    message = diag.message_primary or str(error)
    state = error.sqlstate

    if state == '23502':                                   # NOT NULL
        text = f'Поле «{column_label(table, diag.column_name)}» обязательно для заполнения.'
    elif state == '23505':                                 # UNIQUE
        text = 'Такая запись уже есть: значение должно быть уникальным.'
    elif state == '23503':                                 # FOREIGN KEY
        if deleting:
            text = ('Удалить нельзя: на эту запись ссылаются другие таблицы. '
                    'Сначала удалите или измените связанные записи.')
        else:
            text = 'Указана несуществующая связанная запись.'
    elif state == '23514':                                 # CHECK, домены, триггеры
        match = re.search(r'domain (\w+) violates', message)
        if match and match.group(1) in DOMAIN_HINTS:
            text = 'Данные не прошли проверку: ' + DOMAIN_HINTS[match.group(1)] + '.'
        elif re.search('[А-Яа-я]', message):
            text = message                                 # сообщение триггера
        else:
            text = 'Данные не прошли проверку базы данных.'
    elif state in ('22P02', '22007', '22008', '22003'):
        text = 'Неверный формат значения или число вне допустимого диапазона.'
    elif state == '22001':
        text = 'Значение слишком длинное для этого поля.'
    else:
        text = 'База данных отвергла запись.'
    return text, message


def flash_error(error, table, deleting=False):
    text, technical = explain(error, table, deleting)
    flash(text, 'error')
    flash('Сообщение базы данных: ' + technical, 'tech')


# --------------------------------------------------------------- страницы
@app.route('/')
def index():
    counts = {}
    with connect() as conn:
        for name in TABLES:
            counts[name] = conn.execute(
                sql.SQL('SELECT count(*) AS n FROM {}').format(sql.Identifier(name))
            ).fetchone()['n']
    return render_template('index.html', counts=counts)


@app.route('/t/<name>')
def row_list(name):
    table = get_table(name)
    rows = query(table['list_sql'])
    return render_template('list.html', name=name, t=table, rows=rows)


def render_form(name, table, data, row_id, nxt):
    return render_template('form.html', name=name, t=table, row_id=row_id,
                           fields=build_fields(table, data), nxt=nxt)


@app.route('/t/<name>/new', methods=['GET', 'POST'])
def row_new(name):
    table = get_table(name)
    nxt = safe_next(request.values.get('next'))
    if request.method == 'POST':
        values = collect(table, request.form)
        try:
            with connect() as conn:
                if values:
                    cols = list(values)
                    stmt = sql.SQL('INSERT INTO {} ({}) VALUES ({})').format(
                        sql.Identifier(name),
                        sql.SQL(', ').join(sql.Identifier(c) for c in cols),
                        sql.SQL(', ').join(sql.Placeholder() for _ in cols))
                    conn.execute(stmt, [values[c] for c in cols])
                else:
                    conn.execute(sql.SQL('INSERT INTO {} DEFAULT VALUES')
                                 .format(sql.Identifier(name)))
        except psycopg.Error as error:
            flash_error(error, table)
            return render_form(name, table, request.form, None, nxt)   # данные не сохранены
        flash('Запись добавлена.', 'success')
        return redirect(nxt or url_for('row_list', name=name))
    return render_form(name, table, request.args, None, nxt)


@app.route('/t/<name>/<int:row_id>/edit', methods=['GET', 'POST'])
def row_edit(name, row_id):
    table = get_table(name)
    nxt = safe_next(request.values.get('next'))
    if request.method == 'POST':
        values = collect(table, request.form)
        try:
            with connect() as conn:
                if values:
                    cols = list(values)
                    stmt = sql.SQL('UPDATE {} SET {} WHERE id = %s').format(
                        sql.Identifier(name),
                        sql.SQL(', ').join(
                            sql.SQL('{} = %s').format(sql.Identifier(c)) for c in cols))
                    conn.execute(stmt, [values[c] for c in cols] + [row_id])
        except psycopg.Error as error:
            flash_error(error, table)
            return render_form(name, table, request.form, row_id, nxt)  # данные не сохранены
        flash('Изменения сохранены.', 'success')
        return redirect(nxt or url_for('row_list', name=name))

    cols = [c['name'] for c in table['columns']]
    stmt = sql.SQL('SELECT {} FROM {} WHERE id = %s').format(
        sql.SQL(', ').join(sql.Identifier(c) for c in cols), sql.Identifier(name))
    found = query(stmt, [row_id])
    if not found:
        abort(404)
    data = {k: to_form_value(v) for k, v in found[0].items()}
    return render_form(name, table, data, row_id, nxt)


@app.post('/t/<name>/<int:row_id>/delete')
def row_delete(name, row_id):
    table = get_table(name)
    try:
        with connect() as conn:
            cur = conn.execute(
                sql.SQL('DELETE FROM {} WHERE id = %s').format(sql.Identifier(name)),
                [row_id])
            deleted = cur.rowcount
        flash('Запись удалена.' if deleted else 'Запись не найдена.',
              'success' if deleted else 'error')
    except psycopg.Error as error:
        flash_error(error, table, deleting=True)
    return redirect(safe_next(request.form.get('next')) or url_for('row_list', name=name))


@app.route('/orders/<int:order_id>')
def order_detail(order_id):
    """Гостевой счёт: данные заказа, позиции и итоги из представления order_totals."""
    orders = query("""
        SELECT o.id, o.created_at, o.guests_count, o.payment_method, o.tip,
               t.number AS table_number, t.zone,
               e.last_name || ' ' || e.first_name AS employee,
               c.last_name || ' ' || c.first_name AS customer,
               l.name AS level_name, l.discount_percent
          FROM orders o
          JOIN dining_tables t ON t.id = o.table_id
          JOIN employees e     ON e.id = o.employee_id
          LEFT JOIN customers c ON c.id = o.customer_id
          LEFT JOIN loyalty_levels l ON l.id = c.level_id
         WHERE o.id = %s""", [order_id])
    if not orders:
        abort(404)
    items = query("""
        SELECT i.id, d.name AS dish, i.quantity, i.unit_price,
               i.quantity * i.unit_price AS line_sum
          FROM order_items i
          JOIN dishes d ON d.id = i.dish_id
         WHERE i.order_id = %s
         ORDER BY i.id""", [order_id])
    totals = query('SELECT * FROM order_totals WHERE order_id = %s', [order_id])[0]
    return render_template('order.html', name='orders', o=orders[0], items=items, totals=totals)


@app.errorhandler(psycopg.OperationalError)
def database_unavailable(error):
    return render_template('error.html', details=str(error)), 500


@app.errorhandler(404)
def not_found(error):
    return render_template('error.html', details='Страница или запись не найдена.', not_found=True), 404


if __name__ == '__main__':
    app.run(debug=True)
