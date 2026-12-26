# -*- coding: utf-8 -*-
"""
app_flask.py — אותו Controller בדיוק, הפעם ב-Flask.

=====================================================================
  למה הקובץ הזה קיים
=====================================================================

בשקף על Flask נאמר: „אם תעברו ל-Flask, רק הבקר ישתנה.” הקובץ הזה
הוא ההוכחה — ולא הבטחה.

מה שהשתנה:  הקובץ הזה, במקום app.py.
מה שלא השתנה:  model.py — אף שורה.
               schema.sql — אף שורה.
               index.html, kitchen.html, cli.py — אף שורה.

אפשר להריץ את שתי הגרסאות זו מול זו, על אותו מסד נתונים, ולראות
שהמסכים לא מבחינים ביניהן בכלל:

    python3 app.py        8765      ← הגרסה שכתובה ביד
    python3 app_flask.py  8767      ← הגרסה הזאת

ואז לפתוח את שתי הכתובות. אותה מערכת, שני בקרים.

=====================================================================
  מה Flask חסך כאן
=====================================================================

שני הקבצים נמדדו — שורות קוד ממש, בלי הערות ובלי מחרוזות תיעוד:

    app.py        131 שורות
    app_flask.py   85 שורות      ← 46 שורות פחות, כ-35%

וכל 46 השורות שנעלמו הן צנרת:

    מחלקת Handler ו-do_GET/do_POST  ←  @app.route(...)
    קריאת Content-Length ו-json.loads  ←  request.get_json()
    json.dumps והכותרות             ←  jsonify(...)
    הגשת הקבצים ביד                 ←  send_from_directory(...)
    try/finally לסגירת החיבור בכל פעולה  ←  teardown_appcontext אחד

מה שנשאר הוא רק התוכן: שמונה פעולות, שתיים-שלוש שורות כל אחת.
וזו בדיוק הנקודה — Flask מחליף צנרת, לא תוכן.

(אם תהיתם למה לא ירד יותר: רוב 85 השורות שנשארו הן ההודעות
בעברית ושמות הפעולות — כלומר תוכן. אין framework שימחק אותן.)

=====================================================================
  התקנה
=====================================================================

    pip install flask

בניגוד ל-app.py, הקובץ הזה דורש התקנה. לכן ההדגמה הרגילה נשארת
על app.py — כדי שהיא תרוץ בכיתה על כל מחשב, גם כזה שלא נגעו בו.
"""

import os
import sys

from flask import Flask, g, jsonify, request, send_from_directory

import model
from model import Forbidden

HERE = os.path.dirname(os.path.abspath(__file__))

app = Flask(__name__, static_folder=None)

# בלי זה Flask מקודד עברית כ-א בתשובות ה-JSON. הדפדפן מפענח את
# זה נכון בכל מקרה, אבל כשפותחים api/state/ ישירות כדי להראות אותו
# בכיתה — עדיף שייקרא. ב-app.py זה היה ensure_ascii=False.
app.json.ensure_ascii = False


# =====================================================================
#  הגשת הקבצים — שורה אחת לכל מסך
# =====================================================================
@app.get('/')
def index():
    return send_from_directory(HERE, 'index.html')


@app.get('/<path:filename>')
def static_file(filename):
    """מגיש כל קובץ אחר בתיקייה — kitchen.html, וכל מסך שתוסיפו.

    שימו לב: כדי להוסיף מסך חדש לא צריך לגעת כאן. בדיוק כמו
    ב-app.py, הקובץ פשוט נוסף לתיקייה."""
    return send_from_directory(HERE, filename)


# =====================================================================
#  ה-API — שמונה פעולות, וכל אחת שתיים-שלוש שורות
#
#  זה אותו תוכן בדיוק שנמצא ב-api() של app.py. ההבדל היחיד הוא
#  שבמקום רשימת if על הנתיב, לכל פעולה יש שורת @app.route משלה.
#
#  וכמו שם — אין כאן אף כלל עסקי. אף if שמחליט מה מותר. כל הבדיקות
#  יושבות ב-model.py.
# =====================================================================
def body():
    """גוף הבקשה כמילון. ב-app.py זה שבע שורות של קריאה ידנית."""
    return request.get_json(silent=True) or {}


def db():
    """החיבור למסד הנתונים של הבקשה הנוכחית.

    g הוא מקום אחסון ש-Flask מחזיק לאורך בקשה אחת. פותחים חיבור
    בפעם הראשונה שמבקשים אותו, וכל שאר הפעולות באותה בקשה מקבלות
    את אותו חיבור."""
    if 'db' not in g:
        g.db = model.connect()
    return g.db


@app.teardown_appcontext
def close_db(exc):
    """נסגר לבד בסוף כל בקשה — גם אם נזרקה חריגה באמצע.

    זו דוגמה טובה למה ש-framework נותן: ב-app.py כל פעולה עטופה
    ב-try/finally משלה כדי לסגור את החיבור. כאן זה נכתב פעם אחת."""
    conn = g.pop('db', None)
    if conn is not None:
        conn.close()


@app.errorhandler(Forbidden)
def forbidden(e):
    """כל אילוץ שהמודל אוכף מגיע לכאן.

    זה שיפור אמיתי על app.py: שם ה-try/except עוטף את כל הפעולות
    יחד; כאן Flask מנתב את זה לבד, והפעולות עצמן נשארות נקיות.

    הסטטוס נשאר 200 בכוונה — זו לא תקלה טכנית אלא תשובה עסקית
    („אי אפשר להוסיף מנה להזמנה סגורה”), והמסך מציג אותה כהודעה."""
    return jsonify({'ok': False, 'forbidden': True, 'message': str(e)}), 200


@app.get('/api/state')
def state():
    return jsonify({'ok': True,
                    'tables': model.all_tables(db()),
                    'dishes': model.all_dishes(db()),
                    'orders': model.all_orders(db()),
                    'states': model.STATES})


@app.post('/api/open')
def open_order():
    order = model.open_order(db(), int(body()['table_id']))
    db().commit()
    return jsonify({'ok': True, 'order_id': order.order_id,
                    'message': 'נפתחה הזמנה %d לשולחן %d.'
                               % (order.order_id, order.table.table_id)})


@app.post('/api/add')
def add_line():
    b = body()
    order = model.Order.load(db(), int(b['order_id']))
    dish = model.load_dish(db(), int(b['dish_id']))
    res = order.add_line(dish, max(1, int(b.get('qty', 1))))
    db().commit()
    return jsonify(res)


@app.post('/api/serve')
def serve():
    order = model.Order.load(db(), int(body()['order_id']))
    order.serve()
    db().commit()
    return jsonify({'ok': True, 'message': 'ההזמנה הוגשה.'})


@app.post('/api/bill')
def bill():
    order = model.Order.load(db(), int(body()['order_id']))
    order.request_bill()
    db().commit()
    return jsonify({'ok': True,
                    'message': 'התבקש חשבון. ההזמנה ננעלה — סכום '
                               'לתשלום %.2f ₪.' % order.total()})


@app.post('/api/pay')
def pay():
    b = body()
    order = model.Order.load(db(), int(b['order_id']))
    res = order.pay(b.get('method', 'card'), b.get('simulate', 'approve'))
    db().commit()
    return jsonify(res)


@app.post('/api/cancel')
def cancel():
    order = model.Order.load(db(), int(body()['order_id']))
    order.cancel()
    db().commit()
    return jsonify({'ok': True, 'message': 'ההזמנה בוטלה והשולחן שוחרר.'})


@app.post('/api/reset')
def reset():
    model.build_db()
    return jsonify({'ok': True, 'message': 'ההדגמה אופסה.'})


# =====================================================================
#  נקודת ההתחלה
# =====================================================================
if __name__ == '__main__':
    port = 8767
    if len(sys.argv) > 1:
        try:
            port = int(sys.argv[1])
        except ValueError:
            raise SystemExit('הפורט „%s” אינו מספר. דוגמה: '
                             'python3 app_flask.py 8767' % sys.argv[1])

    # ברירת המחדל כאן היא 8767 ולא 8765, כדי שאפשר יהיה להריץ את
    # שתי הגרסאות במקביל ולהשוות ביניהן.
    model.build_db()
    print('הגרסה ב-Flask רצה:  http://localhost:%d/' % port)
    print('מסך המטבח:          http://localhost:%d/kitchen.html' % port)
    print('לעצירה: Ctrl+C')

    # debug=False בכוונה: במצב debug Flask מפעיל את הקובץ פעמיים,
    # וכך היה בונה את מסד הנתונים מחדש פעמיים בכל הרצה.
    app.run(host='127.0.0.1', port=port, debug=False)
