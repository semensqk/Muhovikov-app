-- =====================================================================
-- База данных ресторана «Муховиков»: создание структуры (PostgreSQL 14+)
-- Запуск из консоли:
--   psql -U postgres -d mukhovikov -f sql/schema.sql
-- Скрипт можно запускать повторно: старые объекты удаляются.
-- =====================================================================

SET client_encoding = 'UTF8';

-- ---------------------------------------------------------------------
-- 0. Очистка (для повторного запуска)
-- ---------------------------------------------------------------------
DROP VIEW  IF EXISTS order_totals;
DROP TABLE IF EXISTS order_items, orders, dishes, dish_categories,
                     dining_tables, employees, customers, loyalty_levels CASCADE;
DROP FUNCTION IF EXISTS check_table_capacity() CASCADE;
DROP FUNCTION IF EXISTS fill_unit_price() CASCADE;
DROP DOMAIN IF EXISTS d_title, d_person_name, d_phone, d_price,
                      d_money_nonneg, d_percent, d_count, d_zone, d_payment;

-- ---------------------------------------------------------------------
-- 1. Домены: повторяющиеся ограничения описаны один раз
-- --------------------------------------------------------------------
-- Название (не пустое)
CREATE DOMAIN d_title AS varchar(100)
    CHECK (btrim(VALUE) <> '');

-- Фамилия или имя (не пустое)
CREATE DOMAIN d_person_name AS varchar(50)
    CHECK (btrim(VALUE) <> '');

-- Телефон: необязательный «+», затем цифры, пробелы, скобки и дефисы
CREATE DOMAIN d_phone AS varchar(20)
    CHECK (VALUE ~ '^\+?[0-9][0-9 ()-]{9,18}$');

-- Цена: строго больше нуля
CREATE DOMAIN d_price AS numeric(10, 2)
    CHECK (VALUE > 0);

-- Денежная сумма, которая может быть нулевой (чаевые)
CREATE DOMAIN d_money_nonneg AS numeric(10, 2)
    CHECK (VALUE >= 0);

-- Процент: от 0 до 100
CREATE DOMAIN d_percent AS numeric(5, 2)
    CHECK (VALUE BETWEEN 0 AND 100);

-- Количество: целое больше нуля
CREATE DOMAIN d_count AS integer
    CHECK (VALUE > 0);

-- Зона зала
CREATE DOMAIN d_zone AS varchar(20)
    CHECK (VALUE IN ('зал', 'веранда'));

-- Способ оплаты
CREATE DOMAIN d_payment AS varchar(20)
    CHECK (VALUE IN ('наличные', 'карта'));

-- ---------------------------------------------------------------------
-- 2. Таблицы
-- ---------------------------------------------------------------------

-- 2.1 Уровни лояльности
CREATE TABLE loyalty_levels (
    id               integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name             d_title   NOT NULL,
    discount_percent d_percent NOT NULL DEFAULT 0,
    CONSTRAINT uq_loyalty_levels_name UNIQUE (name)
);

-- 2.2 Клиенты
CREATE TABLE customers (
    id         integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    last_name  d_person_name NOT NULL,
    first_name d_person_name NOT NULL,
    phone      d_phone       NOT NULL,
    level_id   integer       NOT NULL,
    CONSTRAINT uq_customers_phone UNIQUE (phone),
    CONSTRAINT fk_customers_level FOREIGN KEY (level_id)
        REFERENCES loyalty_levels (id) ON DELETE RESTRICT
);

-- 2.3 Сотрудники
CREATE TABLE employees (
    id         integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    last_name  d_person_name NOT NULL,
    first_name d_person_name NOT NULL,
    job_title  d_title       NOT NULL
);

-- 2.4 Столы
CREATE TABLE dining_tables (
    id       integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    number   d_count NOT NULL,
    capacity d_count NOT NULL,
    zone     d_zone  NOT NULL,
    CONSTRAINT uq_dining_tables_number UNIQUE (number)
);

-- 2.5 Категории блюд
CREATE TABLE dish_categories (
    id         integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name       d_title NOT NULL,
    sort_order d_count NOT NULL,
    CONSTRAINT uq_dish_categories_name UNIQUE (name)
);

-- 2.6 Блюда
CREATE TABLE dishes (
    id          integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name        d_title NOT NULL,
    price       d_price NOT NULL,
    category_id integer NOT NULL,
    CONSTRAINT uq_dishes_name UNIQUE (name),
    CONSTRAINT fk_dishes_category FOREIGN KEY (category_id)
        REFERENCES dish_categories (id) ON DELETE RESTRICT
);

-- 2.7 Заказы
--     customer_id может быть пустым: гость пришёл без карты лояльности
CREATE TABLE orders (
    id             integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    created_at     timestamp      NOT NULL DEFAULT now(),
    guests_count   d_count        NOT NULL,
    payment_method d_payment      NOT NULL,
    tip            d_money_nonneg NOT NULL DEFAULT 0,
    table_id       integer        NOT NULL,
    employee_id    integer        NOT NULL,
    customer_id    integer,
    CONSTRAINT fk_orders_table    FOREIGN KEY (table_id)
        REFERENCES dining_tables (id) ON DELETE RESTRICT,
    CONSTRAINT fk_orders_employee FOREIGN KEY (employee_id)
        REFERENCES employees (id)     ON DELETE RESTRICT,
    CONSTRAINT fk_orders_customer FOREIGN KEY (customer_id)
        REFERENCES customers (id)     ON DELETE RESTRICT
);

-- 2.8 Позиции заказа
--     unit_price можно не указывать: его подставит триггер (цена из меню)
CREATE TABLE order_items (
    id         integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id   integer NOT NULL,
    dish_id    integer NOT NULL,
    quantity   d_count NOT NULL,
    unit_price d_price NOT NULL,
    CONSTRAINT uq_order_items_order_dish UNIQUE (order_id, dish_id),
    CONSTRAINT fk_order_items_order FOREIGN KEY (order_id)
        REFERENCES orders (id) ON DELETE RESTRICT,
    CONSTRAINT fk_order_items_dish  FOREIGN KEY (dish_id)
        REFERENCES dishes (id) ON DELETE RESTRICT
);

-- ---------------------------------------------------------------------
-- 3. Хранимые функции и триггеры
-- ---------------------------------------------------------------------

-- 3.1 Правило Ф-1: количество гостей не больше вместимости стола
CREATE FUNCTION check_table_capacity() RETURNS trigger AS $$
DECLARE
    v_capacity integer;
    v_number   integer;
BEGIN
    SELECT capacity, number
      INTO v_capacity, v_number
      FROM dining_tables
     WHERE id = NEW.table_id;

    IF NEW.guests_count > v_capacity THEN
        RAISE EXCEPTION 'Стол № % вмещает % гостей, а в заказе указано %',
              v_number, v_capacity, NEW.guests_count
              USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_orders_capacity
    BEFORE INSERT OR UPDATE OF guests_count, table_id ON orders
    FOR EACH ROW EXECUTE FUNCTION check_table_capacity();

-- 3.2 Правило Ф-2: цена фиксируется в момент добавления позиции
CREATE FUNCTION fill_unit_price() RETURNS trigger AS $$
BEGIN
    IF NEW.unit_price IS NULL THEN
        SELECT price INTO NEW.unit_price
          FROM dishes
         WHERE id = NEW.dish_id;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_order_items_price
    BEFORE INSERT ON order_items
    FOR EACH ROW EXECUTE FUNCTION fill_unit_price();

-- ---------------------------------------------------------------------
-- 4. Представление: итоги по заказу (правила Ф-4 и Ф-5)
--    сумма блюд, скидка, сервисный сбор, к оплате
-- ---------------------------------------------------------------------
CREATE VIEW order_totals AS
WITH sums AS (
    SELECT o.id AS order_id,
           o.guests_count,
           COALESCE(l.discount_percent, 0)                AS discount_percent,
           COALESCE(SUM(i.quantity * i.unit_price), 0)    AS items_sum
      FROM orders o
      LEFT JOIN order_items    i ON i.order_id = o.id
      LEFT JOIN customers      c ON c.id = o.customer_id
      LEFT JOIN loyalty_levels l ON l.id = c.level_id
     GROUP BY o.id, o.guests_count, l.discount_percent
), disc AS (
    SELECT sums.*,
           ROUND(items_sum * discount_percent / 100, 2) AS discount
      FROM sums
), fee AS (
    SELECT disc.*,
           ROUND((items_sum - discount)
                 * CASE WHEN guests_count >= 8 THEN 10 ELSE 0 END / 100, 2) AS service_fee
      FROM disc
)
SELECT order_id,
       items_sum,
       discount,
       service_fee,
       items_sum - discount + service_fee AS total
  FROM fee;

-- ---------------------------------------------------------------------
-- 5. Комментарии к таблицам (видны в pgAdmin)
-- ---------------------------------------------------------------------
COMMENT ON TABLE loyalty_levels IS 'Уровни программы лояльности и размер скидки';
COMMENT ON TABLE customers      IS 'Клиенты ресторана';
COMMENT ON TABLE employees      IS 'Сотрудники ресторана';
COMMENT ON TABLE dining_tables  IS 'Столы зала и веранды';
COMMENT ON TABLE dish_categories IS 'Категории блюд меню';
COMMENT ON TABLE dishes         IS 'Блюда меню';
COMMENT ON TABLE orders         IS 'Заказы гостей';
COMMENT ON TABLE order_items    IS 'Позиции заказа: какое блюдо и в каком количестве';
COMMENT ON VIEW  order_totals   IS 'Итоги по заказам: сумма, скидка, сбор, к оплате';
