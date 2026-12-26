-- =====================================================================
--  שלב 1 — מהסכמה הרלציונית למסד נתונים   (שיעור 11, שקף 8)
--  המקור: הסכמה שבנינו בשיעור 10.
--      הזמנות     (מספר_הזמנה, תאריך, סטטוס)
--      שורות_הזמנה (מספר_הזמנה, מספר_שורה, קוד_מנה, כמות)
--      מנות       (קוד_מנה, שם, מחיר)
-- =====================================================================

PRAGMA foreign_keys = ON;

CREATE TABLE dishes (
  dish_id   INTEGER PRIMARY KEY,
  name      TEXT    NOT NULL,
  price     REAL    NOT NULL,
  available INTEGER NOT NULL DEFAULT 1   -- המסלול החלופי משיעור 7
);

-- ---------------------------------------------------------------------
--  הטבלה הזאת לא הופיעה בסכמה של שיעור 10 — ראו README, סעיף „מה חסר”.
-- ---------------------------------------------------------------------
CREATE TABLE tables (
  table_id INTEGER PRIMARY KEY,
  seats    INTEGER NOT NULL,
  status   TEXT    NOT NULL DEFAULT 'free'    -- free | occupied
);

CREATE TABLE orders (
  order_id   INTEGER PRIMARY KEY,
  order_date TEXT NOT NULL,
  status     TEXT NOT NULL DEFAULT 'open',
  table_id   INTEGER NOT NULL,
  FOREIGN KEY (table_id) REFERENCES tables(table_id)
);

CREATE TABLE order_lines (
  order_id INTEGER NOT NULL,
  line_no  INTEGER NOT NULL,
  dish_id  INTEGER NOT NULL,
  qty      INTEGER NOT NULL,
  PRIMARY KEY (order_id, line_no),            -- המפתח המורכב, שיעור 10
  FOREIGN KEY (order_id) REFERENCES orders(order_id)
      ON DELETE CASCADE,                      -- ההרכבה משיעור 6
  FOREIGN KEY (dish_id) REFERENCES dishes(dish_id)
);

-- =====================================================  נתוני התחלה
INSERT INTO tables (table_id, seats) VALUES (11, 2), (12, 4), (14, 4), (21, 6);

INSERT INTO dishes (dish_id, name, price, available) VALUES
  (1, 'סלט עונתי',        42.0, 1),
  (2, 'פסטה ברוטב שמנת',  64.0, 1),
  (3, 'שניצל עם צ׳יפס',   72.0, 1),
  (4, 'דג לברק בגריל',    98.0, 0),   -- אזל — מדגים את המסלול החלופי
  (5, 'מרק היום',         38.0, 1),
  (6, 'קינוח שוקולד',     34.0, 1);
