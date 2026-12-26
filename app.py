# -*- coding: utf-8 -*-
"""
ה-Controller — ההדגמה של שיעור 11.

התפקיד שלו צר בכוונה: לקבל בקשה מהדפדפן, לתרגם אותה לקריאה אחת למודל,
ולהחזיר את התשובה כ-JSON. אין כאן שום כלל עסקי, ואין כאן שום החלטה על
מה מותר ומה אסור — כל אלה יושבים ב-model.py.

זה המבנה שמוכר כ-MVC:

    Model      · model.py     — המחלקות, המצבים והכללים (מהתרשימים)
    View       · index.html   — מה שהמשתמש רואה
    Controller · app.py       — הקובץ הזה, שמחבר ביניהם

מבחן מהיר להפרדה: אם תחליטו מחר לעבור ל-Flask, יוחלף רק הקובץ הזה.
model.py לא ישתנה בכלל.

הרצה:   python3 app.py
תלויות: אין. ספרייה סטנדרטית בלבד.


=======================================================================
 רקע קצר למי שלא בנה שרת קודם
=======================================================================

**מה בכלל קורה כשפותחים דף?**

הדפדפן והשרת הם שתי תוכנות נפרדות שמדברות ביניהן ברשת. כשכותבים בדפדפן
http://localhost:8765/, הדפדפן שולח **בקשה** (request), והשרת מחזיר
**תשובה** (response). זהו. כל מה שקורה באתר הוא סדרה של בקשות ותשובות.

  · localhost  = המחשב הזה עצמו. השרת לא נמצא באינטרנט.
  · 8765       = הפּוֹרט. כמו מספר דירה: בכתובת אחת יכולות לרוץ
                 כמה תוכנות, והפורט אומר לאיזו מהן הבקשה מיועדת.

**לבקשה יש שלושה חלקים שחשובים לנו:**

  1. **שיטה** (method) — GET או POST.
     GET = „תן לי משהו” (דף, תמונה, נתונים).
     POST = „קח ממני משהו ועשה בו משהו” (הוסף מנה, שלם).
     זו הסיבה שפתיחת הזמנה היא POST וטעינת המסך היא GET.
  2. **נתיב** (path) — /api/add, /index.html. זה מה שמזהה *איזו*
     פעולה מבקשים. api() שלמטה היא בדיוק טבלת התרגום מנתיב לפעולה.
  3. **גוף** (body) — מידע נוסף, אצלנו ב-JSON. למשל איזו מנה ובאיזו
     כמות. ל-GET בדרך כלל אין גוף.

**ולתשובה:** קוד מספרי (200 = הצליח, 404 = לא נמצא), כותרות שמתארות
את התוכן, ואז התוכן עצמו.

**הדבר הכי מבלבל בקוד הזה — ומי קורא למי:**

אנחנו לא כותבים לולאה שמקשיבה לרשת. הספרייה http.server עושה את זה.
אנחנו רק כותבים מחלקה ובה מתודות בשמות מוסכמים — do_GET ו-do_POST —
והספרייה קוראת להן בעצמה כשמגיעה בקשה מתאימה.

כלומר הכיוון הפוך מהרגיל: **לא אנחנו קוראים לספרייה, אלא היא קוראת
לנו.** אנחנו ממלאים טפסים ריקים שהיא תפעיל בזמן הנכון. זה דפוס נפוץ
מאוד, ובספרים הוא מופיע בשם „היפוך שליטה” (Inversion of Control).

ולכן גם אסור לשנות את השמות do_GET ו-do_POST: הספרייה מחפשת בדיוק
אותם.
"""

import http.server
import json
import os
import socketserver
import sqlite3
import sys
import webbrowser

import model
from model import Forbidden

# התיקייה שבה יושב הקובץ הזה. משמשת כדי למצוא את index.html, כך שההדגמה
# תרוץ גם אם מפעילים אותה מתיקייה אחרת.
HERE = os.path.dirname(os.path.abspath(__file__))

# הפורט שעליו השרת מקשיב. ברירת המחדל היא 8765, ואפשר לבחור אחר בלי
# לערוך את הקובץ — למשל כשתוכנית אחרת כבר תפסה את הפורט:
#     python3 app.py 8766
# אין כאן מעבר אוטומטי לפורט פנוי בכוונה: שתי הרצות במקביל היו כותבות
# לאותו מסד נתונים, וההרצה השנייה הייתה מוחקת את ההדגמה שכבר רצה.
def _chosen_port():
    raw = sys.argv[1] if len(sys.argv) > 1 else os.environ.get('PORT', '8765')
    try:
        n = int(raw)
    except ValueError:
        raise SystemExit('הפורט „%s” אינו מספר. דוגמה: python3 app.py 8766' % raw)
    if not 1024 <= n <= 65535:
        raise SystemExit('הפורט %d מחוץ לטווח המותר (1024—65535).' % n)
    return n


PORT = _chosen_port()


# =====================================================================
#  הניתוב — כל שורה כאן היא פעולה אחת של המשתמש
# =====================================================================
def api(path, body):
    """
    לב ה-Controller: מתרגמת נתיב של בקשה לפעולה אחת במודל.

    פרמטרים:
        path — הנתיב שהגיע מהדפדפן, למשל '/api/add'
        body — המידע שנשלח איתו, כמילון. למשל {'order_id': 1, 'dish_id': 3}

    מחזירה:
        מילון פשוט שיהפוך ל-JSON ויישלח לדפדפן. תמיד יש בו מפתח 'ok'
        שאומר אם הפעולה הצליחה, ובדרך כלל גם 'message' להצגה במסך.

    שימו לב לשני דברים:

    1. כל ענף כאן הוא שתיים־שלוש שורות: לטעון עצם, לקרוא לו למתודה
       אחת, ולהחזיר. אין כאן אף החלטה עסקית — אין כאן שום בדיקה של מה
       מותר. כל הבדיקות האלה יושבות ב-model.py. אם מתחשק להוסיף כאן
       `if` שבודק מצב של הזמנה — זה הסימן שהוא שייך למודל.

    2. conn.commit() אחרי כל פעולה שמשנה נתונים. בלעדיו השינוי מתבצע
       בזיכרון בלבד ונעלם. ב-/api/state אין commit כי היא רק קוראת.
    """
    # פותחים חיבור חדש למסד הנתונים לכל בקשה, וסוגרים בסוף (ב-finally).
    # זה פשוט ובטוח: שתי בקשות במקביל לא חולקות חיבור אחד.
    conn = model.connect()
    try:
        if path == '/api/state':
            return {'ok': True,
                    'tables': model.all_tables(conn),
                    'dishes': model.all_dishes(conn),
                    'orders': model.all_orders(conn),
                    'states': model.STATES}

        if path == '/api/open':
            order = model.open_order(conn, int(body['table_id']))
            conn.commit()
            return {'ok': True, 'order_id': order.order_id,
                    'message': 'נפתחה הזמנה %d לשולחן %d.'
                               % (order.order_id, order.table.table_id)}

        if path == '/api/add':
            order = model.Order.load(conn, int(body['order_id']))
            dish = model.load_dish(conn, int(body['dish_id']))
            res = order.add_line(dish, max(1, int(body.get('qty', 1))))
            conn.commit()
            return dict(res)

        if path == '/api/serve':
            order = model.Order.load(conn, int(body['order_id']))
            order.serve()
            conn.commit()
            return {'ok': True, 'message': 'ההזמנה הוגשה.'}

        if path == '/api/bill':
            order = model.Order.load(conn, int(body['order_id']))
            order.request_bill()
            conn.commit()
            return {'ok': True,
                    'message': 'התבקש חשבון. ההזמנה ננעלה — סכום לתשלום '
                               '%.2f ₪.' % order.total()}

        if path == '/api/pay':
            order = model.Order.load(conn, int(body['order_id']))
            res = order.pay(body.get('method', 'card'),
                            body.get('simulate', 'approve'))
            conn.commit()
            return dict(res)

        if path == '/api/cancel':
            order = model.Order.load(conn, int(body['order_id']))
            order.cancel()
            conn.commit()
            return {'ok': True, 'message': 'ההזמנה בוטלה והשולחן שוחרר.'}

        if path == '/api/reset':
            conn.close()
            model.build_db()
            return {'ok': True, 'message': 'ההדגמה אופסה.'}

        return {'ok': False, 'message': 'לא נמצא'}

    except Forbidden as e:
        # כל שגיאה כאן היא אילוץ מתרשים המצבים, לא תקלה טכנית.
        # שימו לב שה-Controller לא מחליט מה אסור — הוא רק מעביר הלאה.
        return {'ok': False, 'forbidden': True, 'message': str(e)}
    finally:
        try:
            conn.close()
        except sqlite3.ProgrammingError:
            pass


# =====================================================================
#  שרת ה-HTTP — צנרת בלבד
#
#  כל מה שמכאן ולמטה הוא טכני. הוא לא נגזר משום תרשים, ובפרויקט שלכם
#  Flask יחליף את רובו. 
#  מי שרוצה להבין את ההדגמה עצמה — מספיק לקרוא
#  את model.py ואת api() שלמעלה.
# =====================================================================
class Handler(http.server.SimpleHTTPRequestHandler):
    """
    מטפל בבקשה בודדת שהגיעה מהדפדפן.

    נוצר **עותק חדש של המחלקה הזאת לכל בקשה** — זו לא תוכנה שרצה
    ברקע, אלא עצם קצר־חיים שנולד כשהבקשה מגיעה ומת כשהתשובה נשלחת.
    לכן אין טעם לשמור כאן מידע בין בקשות; המידע נשמר במסד הנתונים.

    אנחנו יורשים מ-SimpleHTTPRequestHandler, מחלקה מוכנה שכבר יודעת
    להגיש קבצים מהדיסק. כך index.html מוגש בלי שנכתוב שורה אחת — אנחנו
    רק מוסיפים את הטיפול בנתיבי /api/.

    מה שימושי לדעת על self כאן (הספרייה ממלאת את כל אלה לפנינו):
        self.path     — הנתיב שהתבקש, למשל '/api/add'
        self.headers  — הכותרות של הבקשה
        self.rfile    — זרם לקריאת גוף הבקשה
        self.wfile    — זרם לכתיבת התשובה חזרה לדפדפן
    """

    def __init__(self, *a, **kw):
        """
        מעבירים directory=HERE כדי שהקבצים יוגשו מהתיקייה של הקובץ הזה
        ולא מהתיקייה שממנה הרצנו את הפקודה. בלי זה, הרצה מתיקייה אחרת
        הייתה גורמת ל„404 — index.html לא נמצא”.
        """
        super().__init__(*a, directory=HERE, **kw)

    def _json(self, payload):
        """
        שולחת מילון פייתון בחזרה לדפדפן כ-JSON.

        הקו התחתון בשם הוא מוסכמה בפייתון: „פנימי, לשימוש המחלקה בלבד”.

        ארבעת השלבים כאן הם המבנה של כל תשובת HTTP, תמיד בסדר הזה:
          1. send_response(200)  — „הצליח”. (404 = לא נמצא,
             500 = תקלה בשרת.)
          2. send_header(...)    — מתאר את התוכן: שזה JSON, שהקידוד
             הוא UTF-8 (בלעדיו העברית תישבר), וכמה בייטים נשלחים.
          3. end_headers()       — „נגמרו הכותרות, מתחיל התוכן”.
          4. wfile.write(data)   — התוכן עצמו.

        ensure_ascii=False שומר על עברית קריאה במקום \\u05d0, ו-encode
        הופך את המחרוזת לבייטים — ברשת עוברים בייטים, לא טקסט.
        """
        data = json.dumps(payload, ensure_ascii=False).encode('utf-8')
        self.send_response(200)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        """
        נקראת אוטומטית על ידי הספרייה בכל בקשת GET — „תן לי משהו”.

        שני מקרים:
          · נתיב שמתחיל ב-/api/ — בקשה לנתונים. מעבירים ל-api().
          · כל נתיב אחר — בקשה לקובץ. super() היא המחלקה שירשנו ממנה,
            והיא כבר יודעת לקרוא את הקובץ מהדיסק ולשלוח אותו.

        הפנייה ל-/ מתורגמת ל-/index.html, כי כשכותבים בדפדפן רק את
        הכתובת בלי שם קובץ — זה מה שמצפים לקבל.

        split('?')[0] זורק פרמטרים מהכתובת (?x=1), שלא משתמשים בהם כאן.
        """
        if self.path.startswith('/api/'):
            return self._json(api(self.path.split('?')[0], {}))
        if self.path == '/':
            self.path = '/index.html'
        return super().do_GET()

    def do_POST(self):
        """
        נקראת אוטומטית בכל בקשת POST — „קח ממני משהו ועשה בו משהו”.

        בשונה מ-GET, כאן יש גוף לבקשה, וצריך לקרוא אותו בעצמנו:

          1. Content-Length אומר כמה בייטים נשלחו. **חובה** לקרוא בדיוק
             את המספר הזה — אם נבקש לקרוא „הכול”, התוכנית תיתקע ותחכה
             לנתונים שלא יגיעו.
          2. decode('utf-8') הופך בייטים חזרה לטקסט.
          3. json.loads הופך את הטקסט למילון פייתון.

        ה-try/except מגן מפני גוף פגום: עדיף מילון ריק על קריסה של
        השרת באמצע השיעור.
        """
        length = int(self.headers.get('Content-Length') or 0)
        raw = self.rfile.read(length).decode('utf-8') if length else '{}'
        try:
            body = json.loads(raw)
        except ValueError:
            body = {}
        return self._json(api(self.path.split('?')[0], body))

    def log_message(self, fmt, *args):
        """
        הספרייה מדפיסה כברירת מחדל שורה לטרמינל על כל בקשה. דורסים
        אותה בפונקציה ריקה כדי שהמסך יישאר נקי במהלך השיעור.

        אם רוצים לראות מה הדפדפן מבקש — למשל כשמשהו לא עובד — אפשר
        למחוק את המילה pass ולכתוב במקומה:
            print(self.command, self.path)
        """
        pass


class Server(socketserver.ThreadingMixIn, http.server.HTTPServer):
    """
    השרת עצמו: מחזיק את החיבור לרשת, ולכל בקשה שמגיעה יוצר Handler.

    המחלקה מורכבת משתי מחלקות־אב:
      · HTTPServer     — היודעת לקבל בקשות HTTP.
      · ThreadingMixIn — מוסיפה טיפול בכל בקשה ב„חוט” (thread) נפרד.
        בלעדיה הבקשות מטופלות אחת־אחת, ובקשה אחת איטית הייתה מקפיאה
        את כל הדף. MixIn הוא שם מקובל למחלקה שנועדה רק להוסיף יכולת
        למחלקה אחרת, ולא לעמוד בפני עצמה.

    שתי ההגדרות:
      daemon_threads     — החוטים ייעלמו מיד כשנעצור ב-Ctrl+C, במקום
                            שהתוכנית תחכה להם.
      allow_reuse_address — מרשה לתפוס מיד את אותו פורט אחרי עצירה.
                            בלעדיה מערכת ההפעלה שומרת אותו תפוס עוד
                            כדקה, ואי אפשר להפעיל מחדש מיד.
    """

    daemon_threads = True
    allow_reuse_address = True


# =====================================================================
#  נקודת ההתחלה
#
#  השורה if __name__ == '__main__': אומרת „הרץ את זה רק אם הקובץ הופעל
#  ישירות”. אם מישהו יכתוב import app מקובץ אחר, השרת לא יעלה מעצמו.
# =====================================================================
if __name__ == '__main__':
    # הסדר כאן חשוב: תופסים את הפורט לפני שבונים את מסד הנתונים.
    # אחרת הרצה שנייה בטעות הייתה מוחקת את מסד הנתונים של ההדגמה שכבר רצה
    # ורק אחר כך מגלה שהפורט תפוס.
    try:
        server = Server(('127.0.0.1', PORT), Handler)
    except OSError:
        print('')
        print('הפורט %d תפוס — או שההדגמה כבר רצה, או שתוכנית אחרת' % PORT)
        print('שלך מקשיבה עליו.')
        print('')
        print('הדרך הבטוחה ביותר — פשוט להריץ על פורט אחר:')
        print('        python3 app.py 8766')
        print('')
        print('ואם את בטוחה שזו ההדגמה:')
        print('  · אם היא רצה: פשוט פתחי http://localhost:%d/' % PORT)
        print('  · אם נשאר חלון טרמינל פתוח: לחצי בו Ctrl+C')
        print('  · לבדיקה מי תופס את הפורט:')
        print('        lsof -nP -iTCP:%d -sTCP:LISTEN' % PORT)
        print('')
        print('שימי לב: pkill -f app.py יסגור כל תוכנית בשם app.py,')
        print('ולכן עדיף להריץ על פורט אחר מאשר לסגור בכוח.')
        print('')
        raise SystemExit(1)

    # בונים את מסד הנתונים מאפס בכל הפעלה, כדי שההדגמה תתחיל תמיד
    # מאותה נקודה — חשוב כשמריצים אותה פעמיים באותו שיעור.
    model.build_db()

    url = 'http://localhost:%d/' % PORT
    print('ההדגמה של שיעור 11 רצה:  ' + url)
    print('לעצירה: Ctrl+C')

    # פותח את הדפדפן לבד. עטוף ב-try כי אם זה לא מצליח — לא נורא,
    # אפשר פשוט להדביק את הכתובת ידנית, והשרת עצמו עובד בלי קשר.
    try:
        webbrowser.open(url)
    except Exception:
        pass

    # serve_forever() היא לולאה אינסופית: מחכה לבקשה, מטפלת, וחוזרת.
    # מכאן ואילך התוכנית לא „מסתיימת” — היא ממתינה. Ctrl+C בטרמינל
    # שולח KeyboardInterrupt, וכך יוצאים מהלולאה בצורה מסודרת.
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print('\nנעצר.')
    finally:
        # משחרר את הפורט. ה-finally מבטיח שזה יקרה גם אם משהו נכשל.
        server.server_close()
