"""Описание всех таблиц базы данных для универсального CRUD-интерфейса.

Для каждой таблицы заданы: заголовки, поля формы и SQL-запрос для списка.
Строки SQL ниже - собственные константы приложения, пользовательский ввод
в них не попадает. Значения из форм всегда передаются как параметры.

Символ процента в подписях записан через chr(37), чтобы он не мешал
обработке параметров запроса.
"""

# Подписи для выпадающих списков (поле внешнего ключа выбирается по названию)
LEVEL_LABEL = ("name || ' (скидка ' || discount_percent::float8 || chr(37) || ')'")
CATEGORY_LABEL = "name"
TABLE_LABEL = "'Стол ' || number || ' (' || zone || ', ' || capacity || ' мест)'"
EMPLOYEE_LABEL = "last_name || ' ' || first_name || ' (' || job_title || ')'"
CUSTOMER_LABEL = "last_name || ' ' || first_name || ', ' || phone"
ORDER_LABEL = "'Заказ № ' || id || ' от ' || to_char(created_at, 'DD.MM.YYYY HH24:MI')"
DISH_LABEL = "name || ' (' || price || ' ₽)'"

TABLES = {
    # ------------------------------------------------------------ заказы
    'orders': {
        'title': 'Заказы',
        'one': 'заказ',
        'desc': 'Заказы гостей: стол, официант, клиент, оплата',
        'columns': [
            {'name': 'created_at', 'label': 'Дата и время', 'kind': 'datetime',
             'omit_if_empty': True, 'hint': 'если оставить пустым, будет текущее время'},
            {'name': 'table_id', 'label': 'Стол', 'kind': 'fk', 'required': True,
             'fk': {'table': 'dining_tables', 'label': TABLE_LABEL, 'order': 'number'}},
            {'name': 'employee_id', 'label': 'Официант', 'kind': 'fk', 'required': True,
             'fk': {'table': 'employees', 'label': EMPLOYEE_LABEL, 'order': 'last_name'}},
            {'name': 'customer_id', 'label': 'Клиент', 'kind': 'fk',
             'hint': 'не выбирайте, если гость без карты лояльности',
             'fk': {'table': 'customers', 'label': CUSTOMER_LABEL, 'order': 'last_name'}},
            {'name': 'guests_count', 'label': 'Количество гостей', 'kind': 'int', 'required': True,
             'hint': 'не больше вместимости стола'},
            {'name': 'payment_method', 'label': 'Способ оплаты', 'kind': 'choice', 'required': True,
             'options': ['наличные', 'карта']},
            {'name': 'tip', 'label': 'Чаевые, ₽', 'kind': 'number', 'step': '0.01',
             'omit_if_empty': True, 'hint': 'если оставить пустым, будет 0'},
        ],
        'list_sql': """
            SELECT o.id, o.created_at, t.number AS table_number,
                   e.last_name || ' ' || e.first_name AS employee,
                   COALESCE(c.last_name || ' ' || c.first_name, '-') AS customer,
                   o.guests_count, o.payment_method, o.tip, ot.total
              FROM orders o
              JOIN dining_tables t ON t.id = o.table_id
              JOIN employees e     ON e.id = o.employee_id
              LEFT JOIN customers c ON c.id = o.customer_id
              LEFT JOIN order_totals ot ON ot.order_id = o.id
             ORDER BY o.id DESC""",
        'list_cols': [('id', '№'), ('created_at', 'Дата и время'), ('table_number', 'Стол'),
                      ('employee', 'Официант'), ('customer', 'Клиент'), ('guests_count', 'Гостей'),
                      ('payment_method', 'Оплата'), ('tip', 'Чаевые, ₽'), ('total', 'К оплате, ₽')],
        'extra_link': 'Счёт',
    },
    'order_items': {
        'title': 'Позиции заказов',
        'one': 'позицию заказа',
        'desc': 'Какие блюда и в каком количестве входят в заказ',
        'columns': [
            {'name': 'order_id', 'label': 'Заказ', 'kind': 'fk', 'required': True,
             'fk': {'table': 'orders', 'label': ORDER_LABEL, 'order': 'id DESC'}},
            {'name': 'dish_id', 'label': 'Блюдо', 'kind': 'fk', 'required': True,
             'fk': {'table': 'dishes', 'label': DISH_LABEL, 'order': 'name'}},
            {'name': 'quantity', 'label': 'Количество порций', 'kind': 'int', 'required': True},
            {'name': 'unit_price', 'label': 'Цена порции, ₽', 'kind': 'number', 'step': '0.01',
             'omit_if_empty': True, 'hint': 'если оставить пустым, цена возьмётся из меню'},
        ],
        'list_sql': """
            SELECT i.id, i.order_id, d.name AS dish, i.quantity, i.unit_price,
                   i.quantity * i.unit_price AS line_sum
              FROM order_items i
              JOIN dishes d ON d.id = i.dish_id
             ORDER BY i.order_id DESC, i.id""",
        'list_cols': [('id', '№'), ('order_id', 'Заказ №'), ('dish', 'Блюдо'),
                      ('quantity', 'Кол-во'), ('unit_price', 'Цена, ₽'), ('line_sum', 'Сумма, ₽')],
    },
    # ------------------------------------------------------- справочники
    'customers': {
        'title': 'Клиенты',
        'one': 'клиента',
        'desc': 'Гости с картой лояльности',
        'columns': [
            {'name': 'last_name', 'label': 'Фамилия', 'kind': 'text', 'required': True},
            {'name': 'first_name', 'label': 'Имя', 'kind': 'text', 'required': True},
            {'name': 'phone', 'label': 'Телефон', 'kind': 'text', 'required': True,
             'hint': 'например, +7 900 000-00-06'},
            {'name': 'level_id', 'label': 'Уровень лояльности', 'kind': 'fk', 'required': True,
             'fk': {'table': 'loyalty_levels', 'label': LEVEL_LABEL, 'order': 'discount_percent'}},
        ],
        'list_sql': """
            SELECT c.id, c.last_name, c.first_name, c.phone,
                   l.name AS level, l.discount_percent
              FROM customers c
              JOIN loyalty_levels l ON l.id = c.level_id
             ORDER BY c.id""",
        'list_cols': [('id', '№'), ('last_name', 'Фамилия'), ('first_name', 'Имя'),
                      ('phone', 'Телефон'), ('level', 'Уровень'), ('discount_percent', 'Скидка, %')],
    },
    'loyalty_levels': {
        'title': 'Уровни лояльности',
        'one': 'уровень лояльности',
        'desc': 'Название уровня и процент скидки',
        'columns': [
            {'name': 'name', 'label': 'Название', 'kind': 'text', 'required': True},
            {'name': 'discount_percent', 'label': 'Скидка, %', 'kind': 'number', 'step': '0.01',
             'omit_if_empty': True, 'hint': 'от 0 до 100; если оставить пустым, будет 0'},
        ],
        'list_sql': "SELECT id, name, discount_percent FROM loyalty_levels ORDER BY id",
        'list_cols': [('id', '№'), ('name', 'Название'), ('discount_percent', 'Скидка, %')],
    },
    'dishes': {
        'title': 'Блюда',
        'one': 'блюдо',
        'desc': 'Меню ресторана с ценами',
        'columns': [
            {'name': 'name', 'label': 'Название', 'kind': 'text', 'required': True},
            {'name': 'price', 'label': 'Цена, ₽', 'kind': 'number', 'step': '0.01', 'required': True},
            {'name': 'category_id', 'label': 'Категория', 'kind': 'fk', 'required': True,
             'fk': {'table': 'dish_categories', 'label': CATEGORY_LABEL, 'order': 'sort_order'}},
        ],
        'list_sql': """
            SELECT d.id, d.name, d.price, c.name AS category
              FROM dishes d
              JOIN dish_categories c ON c.id = d.category_id
             ORDER BY c.sort_order, d.name""",
        'list_cols': [('id', '№'), ('name', 'Название'), ('price', 'Цена, ₽'), ('category', 'Категория')],
    },
    'dish_categories': {
        'title': 'Категории блюд',
        'one': 'категорию блюд',
        'desc': 'Разделы меню и порядок их вывода',
        'columns': [
            {'name': 'name', 'label': 'Название', 'kind': 'text', 'required': True},
            {'name': 'sort_order', 'label': 'Порядок вывода', 'kind': 'int', 'required': True,
             'hint': 'целое число больше 0'},
        ],
        'list_sql': "SELECT id, name, sort_order FROM dish_categories ORDER BY sort_order",
        'list_cols': [('id', '№'), ('name', 'Название'), ('sort_order', 'Порядок вывода')],
    },
    'dining_tables': {
        'title': 'Столы',
        'one': 'стол',
        'desc': 'Столы зала и веранды',
        'columns': [
            {'name': 'number', 'label': 'Номер стола', 'kind': 'int', 'required': True},
            {'name': 'capacity', 'label': 'Вместимость (мест)', 'kind': 'int', 'required': True},
            {'name': 'zone', 'label': 'Зона', 'kind': 'choice', 'required': True,
             'options': ['зал', 'веранда']},
        ],
        'list_sql': "SELECT id, number, capacity, zone FROM dining_tables ORDER BY number",
        'list_cols': [('id', '№'), ('number', 'Номер стола'), ('capacity', 'Мест'), ('zone', 'Зона')],
    },
    'employees': {
        'title': 'Сотрудники',
        'one': 'сотрудника',
        'desc': 'Официанты, администраторы, управляющие',
        'columns': [
            {'name': 'last_name', 'label': 'Фамилия', 'kind': 'text', 'required': True},
            {'name': 'first_name', 'label': 'Имя', 'kind': 'text', 'required': True},
            {'name': 'job_title', 'label': 'Должность', 'kind': 'text', 'required': True,
             'hint': 'например, официант'},
        ],
        'list_sql': "SELECT id, last_name, first_name, job_title FROM employees ORDER BY id",
        'list_cols': [('id', '№'), ('last_name', 'Фамилия'), ('first_name', 'Имя'),
                      ('job_title', 'Должность')],
    },
}
