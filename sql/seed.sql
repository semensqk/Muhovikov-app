-- =====================================================================
-- База данных ресторана «Муховиков»: тестовые данные
-- Запускать ПОСЛЕ schema.sql:
--   psql -U postgres -d mukhovikov -f sql/seed.sql
-- Скрипт можно запускать повторно: таблицы сначала очищаются.
-- =====================================================================

SET client_encoding = 'UTF8';

TRUNCATE order_items, orders, dishes, dish_categories, dining_tables,
         employees, customers, loyalty_levels
         RESTART IDENTITY CASCADE;

-- Уровни лояльности
INSERT INTO loyalty_levels (name, discount_percent) VALUES
    ('Базовый', 0),
    ('Бронза',  3),
    ('Серебро', 5),
    ('Золото',  10);

-- Клиенты
INSERT INTO customers (last_name, first_name, phone, level_id)
SELECT v.last_name, v.first_name, v.phone, l.id
  FROM (VALUES
        ('Шабельник',  'Вика',   '+7 900 000-00-01', 'Серебро'),
        ('Перков',     'Кирилл', '+7 900 000-00-02', 'Золото'),
        ('Татаров',    'Егор',   '+7 900 000-00-03', 'Бронза'),
        ('Мигин',      'Егор',   '+7 900 000-00-04', 'Базовый'),
        ('Ахметзянов', 'Артем',  '+7 900 000-00-05', 'Серебро')
       ) AS v(last_name, first_name, phone, level_name)
  JOIN loyalty_levels l ON l.name = v.level_name;

-- Сотрудники
INSERT INTO employees (last_name, first_name, job_title) VALUES
    ('Муховиков',  'Семен',     'официант'),
    ('Колесников', 'Александр', 'официант'),
    ('Асланов',    'Вусал',     'официант'),
    ('Подтынный',  'Никита',    'администратор зала'),
    ('Черепенин',  'Вячеслав',  'управляющий');

-- Столы
INSERT INTO dining_tables (number, capacity, zone) VALUES
    (1,  2, 'зал'),
    (2,  2, 'зал'),
    (3,  4, 'зал'),
    (4,  4, 'зал'),
    (5,  6, 'зал'),
    (6,  6, 'веранда'),
    (7,  4, 'зал'),
    (8, 10, 'веранда');

-- Категории блюд
INSERT INTO dish_categories (name, sort_order) VALUES
    ('Салаты',  1),
    ('Супы',    2),
    ('Горячее', 3),
    ('Десерты', 4),
    ('Напитки', 5);

-- Блюда
INSERT INTO dishes (name, price, category_id)
SELECT v.name, v.price, c.id
  FROM (VALUES
        ('Салат Цезарь с курицей',          420.00, 'Салаты'),
        ('Греческий салат',                 380.00, 'Салаты'),
        ('Борщ с пампушками',               390.00, 'Супы'),
        ('Крем-суп грибной',                340.00, 'Супы'),
        ('Стейк рибай',                    1890.00, 'Горячее'),
        ('Утиная грудка с вишнёвым соусом', 1250.00, 'Горячее'),
        ('Паста карбонара',                 560.00, 'Горячее'),
        ('Тирамису',                        350.00, 'Десерты'),
        ('Чизкейк Нью-Йорк',                330.00, 'Десерты'),
        ('Лимонад домашний',                250.00, 'Напитки'),
        ('Морс клюквенный',                 180.00, 'Напитки'),
        ('Кофе американо',                  160.00, 'Напитки')
       ) AS v(name, price, category_name)
  JOIN dish_categories c ON c.name = v.category_name;

-- Заказы. Номер 412 задан явно, чтобы совпадал с примером гостевого счёта
-- из отчёта; последующие заказы получат номера, начиная с 417.
INSERT INTO orders (id, created_at, guests_count, payment_method, tip,
                    table_id, employee_id, customer_id)
OVERRIDING SYSTEM VALUE
VALUES
    (412, '2026-10-16 20:35', 2, 'карта',    300,
        (SELECT id FROM dining_tables WHERE number = 7),
        (SELECT id FROM employees     WHERE last_name = 'Муховиков'),
        (SELECT id FROM customers     WHERE phone = '+7 900 000-00-01')),
    (413, '2026-10-16 21:10', 4, 'наличные',   0,
        (SELECT id FROM dining_tables WHERE number = 4),
        (SELECT id FROM employees     WHERE last_name = 'Колесников'),
        (SELECT id FROM customers     WHERE phone = '+7 900 000-00-02')),
    (414, '2026-10-17 13:20', 1, 'карта',     50,
        (SELECT id FROM dining_tables WHERE number = 1),
        (SELECT id FROM employees     WHERE last_name = 'Асланов'),
        NULL),
    (415, '2026-10-17 19:00', 8, 'карта',   1500,
        (SELECT id FROM dining_tables WHERE number = 8),
        (SELECT id FROM employees     WHERE last_name = 'Муховиков'),
        (SELECT id FROM customers     WHERE phone = '+7 900 000-00-05')),
    (416, '2026-10-18 20:00', 3, 'наличные', 200,
        (SELECT id FROM dining_tables WHERE number = 3),
        (SELECT id FROM employees     WHERE last_name = 'Колесников'),
        (SELECT id FROM customers     WHERE phone = '+7 900 000-00-03'));

-- Следующий заказ, созданный через приложение, получит номер 417
ALTER TABLE orders ALTER COLUMN id RESTART WITH 417;

-- Позиции заказов. Цену (unit_price) подставляет триггер из меню.
INSERT INTO order_items (order_id, dish_id, quantity)
SELECT v.order_id, d.id, v.qty
  FROM (VALUES
        (412, 'Борщ с пампушками',               2),
        (412, 'Стейк рибай',                     1),
        (412, 'Лимонад домашний',                2),

        (413, 'Паста карбонара',                 2),
        (413, 'Греческий салат',                 1),
        (413, 'Тирамису',                        2),
        (413, 'Кофе американо',                  2),

        (414, 'Крем-суп грибной',                1),
        (414, 'Кофе американо',                  1),
        (414, 'Чизкейк Нью-Йорк',                1),

        (415, 'Утиная грудка с вишнёвым соусом', 4),
        (415, 'Стейк рибай',                     2),
        (415, 'Салат Цезарь с курицей',          4),
        (415, 'Лимонад домашний',                4),
        (415, 'Тирамису',                        4),

        (416, 'Паста карбонара',                 1),
        (416, 'Борщ с пампушками',               1),
        (416, 'Стейк рибай',                     1),
        (416, 'Морс клюквенный',                 2)
       ) AS v(order_id, dish_name, qty)
  JOIN dishes d ON d.name = v.dish_name;

-- Проверка: итоги по заказам.
-- Для заказа 412 должно получиться: 3170.00 / 158.50 / 0.00 / 3011.50
SELECT * FROM order_totals ORDER BY order_id;
