# -*- coding: utf-8 -*-
"""
ה-Model — עולם התוכן של המסעדה.

זהו החלק שנגזר ישירות מהתרשימים:

    שיעור 6  · תרשים מחלקות  →  Dish, OrderLine, Order, Table
    שיעור 7  · תיאור מילולי  →  שלושת התרחישים, והמסלול החלופי
    שיעור 8  · תרשים רצף     →  מי קורא למי (Order.pay פונה לסליקה, לא המסך)
    שיעור 9  · תרשים מצבים   →  STATES, TRANSITIONS, Order._go
    שיעור 10 · סכמה רלציונית →  schema.sql

שימו לב למה שאין כאן: אין HTML, אין JSON, ואין אזכור אחד של רשת או של
דפדפן. הקובץ הזה לא יודע שיש בכלל מסך. זו כל הנקודה של ההפרדה — אפשר
להחליף את המסך, ואפילו לעבור ל-Flask, בלי לגעת בשורה אחת כאן.
"""

import os
import sqlite3
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(HERE, 'restaurant.db')


# =====================================================================
#  גישה למסד הנתונים — שלב 1
# =====================================================================
def connect():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA foreign_keys = ON')
    return conn


def build_db():
    """בונה את מסד הנתונים מאפס לפי schema.sql, כדי שההדגמה תהיה חזרתית."""
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)
    with open(os.path.join(HERE, 'schema.sql'), encoding='utf-8') as f:
        ddl = f.read()
    conn = connect()
    conn.executescript(ddl)
    conn.commit()
    conn.close()


# =====================================================================
#  שיעור 9 — תרשים המצבים, כטבלה אחת
#
#  זה הלב של ההדגמה. כל מעבר שמופיע כאן צויר בתרשים; כל מעבר שאינו כאן
#  פשוט לא צויר — ולכן הוא אסור. שימו לב ש-'closed' אינו מופיע כמקור
#  לשום מעבר: מ„נסגרה” אין שום חץ יוצא.
# =====================================================================
STATES = {
    'open':             'פתוחה',
    'in_prep':          'בהכנה',
    'served':           'הוגשה',
    'awaiting_payment': 'ממתינה לתשלום',
    'closed':           'נסגרה',
    'cancelled':        'בוטלה',
}

TRANSITIONS = {
    'open':             {'in_prep', 'awaiting_payment', 'cancelled'},
    'in_prep':          {'served', 'awaiting_payment', 'cancelled'},
    'served':           {'awaiting_payment'},
    # המעבר לעצמו הוא הלולאה משיעור 8 — חיוב שנדחה
    'awaiting_payment': {'awaiting_payment', 'closed'},
    'closed':           set(),
    'cancelled':        set(),
}

# מצב־העל „לפני הגשה” משיעור 9: רק ממנו יוצא החץ ל„בוטלה”.
# „הוגשה” נמצא מחוץ למסגרת — אחרי שהאוכל יצא אי אפשר לבטל, והדרך
# היחידה קדימה היא לבקש חשבון.
BEFORE_SERVING = {'open', 'in_prep'}

# ה-entry על „ממתינה לתשלום”: ההזמנה ננעלת ואינה מקבלת עוד מנות
LOCKED = {'awaiting_payment', 'closed', 'cancelled'}


class Forbidden(Exception):
    """מעבר שלא צויר בתרשים המצבים."""


# =====================================================================
#  שיעור 6 — המחלקות.  שיעור 8 — מי קורא למי.
# =====================================================================
class Dish:
    """מנה. יודעת את המחיר שלה, ויודעת אם היא זמינה."""

    def __init__(self, row):
        self.dish_id = row['dish_id']
        self.name = row['name']
        self.price = row['price']
        self._available = bool(row['available'])

    def is_available(self):
        return self._available


class OrderLine:
    """שורת הזמנה. היא שמחשבת את המחיר שלה — לא ההזמנה ולא המסך."""

    def __init__(self, line_no, dish, qty):
        self.line_no = line_no
        self.dish = dish
        self.qty = qty

    def price(self):
        return self.dish.price * self.qty


class Table:
    """שולחן. יודע לתפוס את עצמו ולשחרר את עצמו."""

    def __init__(self, conn, table_id):
        self.conn = conn
        self.table_id = table_id

    def occupy(self):
        self.conn.execute("UPDATE tables SET status='occupied' "
                          "WHERE table_id=?", (self.table_id,))

    def release(self):
        self.conn.execute("UPDATE tables SET status='free' "
                          "WHERE table_id=?", (self.table_id,))


class Payments:
    """
    מערכת הסליקה — שחקן חיצוני, לא חלק מהמערכת שלנו (שיעור 8).
    כאן היא מדומה כדי שאפשר יהיה להדגים גם חיוב שנדחה.
    """

    def charge(self, amount, method, simulate='approve'):
        return simulate == 'approve'


payments = Payments()


class Order:
    """
    הזמנה. היא שמחשבת את הסכום שלה, והיא זו שפונה לסליקה —
    בדיוק כמו בתרשים הרצף משיעור 8. המסך רק מבקש ומציג.
    """

    def __init__(self, conn, row):
        self.conn = conn
        self.order_id = row['order_id']
        self.order_date = row['order_date']
        self.status = row['status']
        self.table = Table(conn, row['table_id'])
        self.lines = self._load_lines()

    # ---------------------------------------------------------- טעינה
    def _load_lines(self):
        rows = self.conn.execute(
            'SELECT l.line_no, l.qty, d.dish_id, d.name, d.price, d.available '
            'FROM order_lines l JOIN dishes d ON d.dish_id = l.dish_id '
            'WHERE l.order_id = ? ORDER BY l.line_no', (self.order_id,)
        ).fetchall()
        return [OrderLine(r['line_no'], Dish(r), r['qty']) for r in rows]

    @staticmethod
    def load(conn, order_id):
        row = conn.execute('SELECT * FROM orders WHERE order_id = ?',
                           (order_id,)).fetchone()
        if row is None:
            raise Forbidden('ההזמנה אינה קיימת')
        return Order(conn, row)

    # --------------------------------------------- מעברי מצב, שיעור 9
    def _go(self, new_status):
        """
        המקום היחיד בקוד שמשנה סטטוס. כל מעבר עובר דרך כאן, ולכן אי אפשר
        לעקוף את תרשים המצבים בלי לשנות את TRANSITIONS.
        """
        if new_status not in TRANSITIONS[self.status]:
            raise Forbidden(
                'אי אפשר לעבור מ„%s” ל„%s” — מעבר כזה לא צויר בתרשים '
                'המצבים.' % (STATES[self.status], STATES[new_status]))
        self.status = new_status
        self.conn.execute('UPDATE orders SET status=? WHERE order_id=?',
                          (new_status, self.order_id))

    # ------------------------------------- תרחיש 2: הוספת מנה להזמנה
    def add_line(self, dish, qty):
        # האילוץ שנגזר מתרשים המצבים: רק הזמנה פתוחה מקבלת מנות
        if self.status in LOCKED:
            raise Forbidden(
                'אפשר להוסיף מנה רק להזמנה פתוחה. ההזמנה הזאת במצב „%s”.'
                % STATES[self.status])

        # המסלול החלופי מהתיאור המילולי בשיעור 7
        if not dish.is_available():
            return {'ok': False, 'message': 'המנה „%s” אינה זמינה כעת — '
                                            'לא נוספה להזמנה.' % dish.name}

        line_no = (max((l.line_no for l in self.lines), default=0)) + 1
        self.conn.execute(
            'INSERT INTO order_lines (order_id, line_no, dish_id, qty) '
            'VALUES (?,?,?,?)', (self.order_id, line_no, dish.dish_id, qty))
        self.lines.append(OrderLine(line_no, dish, qty))

        # המנה הראשונה שולחת את ההזמנה למטבח
        if self.status == 'open':
            self._go('in_prep')

        return {'ok': True, 'message': 'נוספה שורה: %s × %d' % (dish.name, qty)}

    def serve(self):
        self._go('served')

    def cancel(self):
        if self.status not in BEFORE_SERVING:
            raise Forbidden(
                'אפשר לבטל הזמנה רק לפני שהאוכל הוגש. ההזמנה במצב „%s”. '
                'ויתור על תשלום אחרי הגשה הוא זיכוי — מושג אחר, שדורש '
                'הרשאה של מנהל.' % STATES[self.status])
        self._go('cancelled')
        self.table.release()

    # ------------------------------ תרחיש 3: סגירת חשבון ותשלום
    def total(self):
        """ההזמנה מחשבת את הסכום שלה מהשורות — תרשים הרצף, שיעור 8."""
        return sum(line.price() for line in self.lines)

    def request_bill(self):
        self._go('awaiting_payment')   # ה-entry כאן נועל את ההזמנה

    def pay(self, method, simulate='approve'):
        if self.status != 'awaiting_payment':
            raise Forbidden(
                'אי אפשר לשלם לפני שהתבקש חשבון. ההזמנה במצב „%s”.'
                % STATES[self.status])

        ok = payments.charge(self.total(), method, simulate)
        if not ok:
            # הלולאה משיעור 8: נשארים ב„ממתינה לתשלום” ומנסים שוב
            self._go('awaiting_payment')
            return {'ok': False,
                    'message': 'החיוב נדחה. ההזמנה נשארה במצב „ממתינה '
                               'לתשלום” — אפשר לנסות אמצעי תשלום אחר.'}

        self.close()
        self.table.release()
        return {'ok': True,
                'message': 'שולם %.2f ₪. ההזמנה נסגרה והשולחן שוחרר.'
                           % self.total()}

    def close(self):
        # האילוץ השני מתרשים המצבים
        if self.status != 'awaiting_payment':
            raise Forbidden('אי אפשר לסגור לפני שהחיוב אושר.')
        self._go('closed')

    # ------------------------------------------------------- תצוגה
    def to_dict(self):
        """
        מילון פשוט לשימוש ה-View. שימו לב שזה עדיין לא JSON — ההמרה
        לפורמט רשת היא תפקיד ה-Controller, לא תפקיד המודל.
        """
        return {
            'order_id': self.order_id,
            'order_date': self.order_date,
            'status': self.status,
            'status_he': STATES[self.status],
            'table_id': self.table.table_id,
            'locked': self.status in LOCKED,
            'allowed': sorted(TRANSITIONS[self.status]),
            'total': round(self.total(), 2),
            'lines': [{'line_no': l.line_no, 'name': l.dish.name,
                       'qty': l.qty, 'price': round(l.price(), 2)}
                      for l in self.lines],
        }


# ------------------------------- תרחיש 1: פתיחת הזמנה לשולחן
def open_order(conn, table_id):
    row = conn.execute('SELECT * FROM tables WHERE table_id=?',
                       (table_id,)).fetchone()
    if row is None:
        raise Forbidden('השולחן אינו קיים')
    if row['status'] == 'occupied':
        raise Forbidden('לשולחן %d יש כבר הזמנה פתוחה. תנאי הקדם של '
                        '„פתיחת הזמנה” הוא שולחן פנוי.' % table_id)

    cur = conn.execute(
        "INSERT INTO orders (order_date, status, table_id) VALUES (?,'open',?)",
        (date.today().isoformat(), table_id))
    order = Order.load(conn, cur.lastrowid)
    order.table.occupy()
    return order


def load_dish(conn, dish_id):
    row = conn.execute('SELECT * FROM dishes WHERE dish_id=?',
                       (dish_id,)).fetchone()
    if row is None:
        raise Forbidden('המנה אינה קיימת')
    return Dish(row)


def all_tables(conn):
    return [dict(r) for r in conn.execute(
        'SELECT * FROM tables ORDER BY table_id')]


def all_dishes(conn):
    return [dict(r) for r in conn.execute(
        'SELECT * FROM dishes ORDER BY dish_id')]


def all_orders(conn):
    return [Order(conn, r).to_dict() for r in conn.execute(
        'SELECT * FROM orders ORDER BY order_id DESC')]
