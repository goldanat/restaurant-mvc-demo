"""
cli.py — View שנייה לאותה מערכת בדיוק.

=====================================================================
  למה הקובץ הזה קיים
=====================================================================

זו ההוכחה לטענה של שקף הארכיטקטורה: **התצוגה ניתנת להחלפה.**

הקובץ הזה הוא מסך שלישי למערכת — והפעם לא דף HTML אלא טרמינל.
אין בו דפדפן, אין בו HTML, אין בו JSON, ואין בו שרת. הוא מדבר
ישירות עם model.py.

ומה היה צריך לשנות ב-model.py כדי שזה יעבוד?  **כלום. אף שורה.**

זה לא במקרה. ב-model.py אין אף אזכור של מסך, של דפדפן או של רשת —
ולכן הוא לא יודע בכלל מי מציג אותו. כל עוד זה המצב, אפשר לתלות עליו
כמה תצוגות שרוצים.

אותו דבר בדיוק עובד בכיוון השני: app.py (ה-Controller) גם הוא לא
יודע מה יש ב-index.html. הוא רק מתרגם בקשה לקריאה אחת למודל.

=====================================================================
  איך מריצים
=====================================================================

    python3 cli.py            — מצב אינטראקטיבי, עם תפריט
    python3 cli.py --demo     — מריץ את התרחיש המלא לבד ומדפיס הכול

מצב --demo נוח להקרנה בכיתה: הוא מריץ פתיחת הזמנה, הוספת מנות,
בקשת חשבון, ניסיון אסור, ותשלום — ומדפיס את כל המסלול.

שימו לב: cli.py ו-app.py חולקים את אותו מסד נתונים. אם ההדגמה
בדפדפן רצה במקביל, שניהם יראו את אותן הזמנות — וזה אפקט יפה
להראות בכיתה.
"""

import os
import sys

import model
from model import Forbidden


# =====================================================================
#  הצגה — החלק היחיד בקובץ הזה שהוא באמת „תצוגה”
# =====================================================================
def money(x):
    return '%.2f ₪' % x


def show_state(conn):
    """מצייר את מצב המסעדה כולה כטקסט."""
    print('')
    print('=' * 62)
    print('  המסעדה — מצב נוכחי')
    print('=' * 62)

    print('')
    print('  שולחנות:')
    for t in model.all_tables(conn):
        mark = '●' if t['status'] == 'occupied' else '○'
        word = 'תפוס' if t['status'] == 'occupied' else 'פנוי'
        print('    %s  שולחן %-3d  %d מקומות   %s'
              % (mark, t['table_id'], t['seats'], word))

    orders = model.all_orders(conn)
    if not orders:
        print('')
        print('  אין הזמנות.')
        return

    print('')
    print('  הזמנות:')
    for o in orders:
        print('')
        print('    הזמנה %-3d  שולחן %-3d  [%s]%s'
              % (o['order_id'], o['table_id'], o['status_he'],
                 '  נעולה' if o['locked'] else ''))
        for l in o['lines']:
            print('        %-22s  × %-2d  %10s'
                  % (l['name'], l['qty'], money(l['price'])))
        if o['lines']:
            print('        %-22s       %10s' % ('סה״כ', money(o['total'])))

        # המעברים המותרים מגיעים ישירות מ-TRANSITIONS שבמודל —
        # כלומר מתרשים המצבים של שיעור 9. התצוגה לא מחליטה כלום.
        allowed = ', '.join(model.STATES[s] for s in o['allowed'])
        print('        מעברים מותרים: %s' % (allowed or '— אין —'))


def show_menu(conn):
    print('')
    print('  התפריט:')
    for d in model.all_dishes(conn):
        mark = ' ' if d['available'] else '✕'
        note = '' if d['available'] else '   (אזל)'
        print('    %s %-3d %-24s %10s%s'
              % (mark, d['dish_id'], d['name'], money(d['price']), note))


# =====================================================================
#  מצב ההדגמה — מריץ את התרחיש לבד
# =====================================================================
def demo():
    """
    מריץ את אותו מסלול שמראים בדפדפן, ומדפיס כל שלב.

    שימו לב שכל שורה כאן היא קריאה אחת למודל — בדיוק אותן קריאות
    ש-app.py עושה כשלוחצים על כפתור במסך. זה אותו קוד עסקי.
    """
    model.build_db()
    conn = model.connect()

    def step(title):
        print('')
        print('-' * 62)
        print('  ' + title)
        print('-' * 62)

    try:
        show_menu(conn)

        step('1. פתיחת הזמנה לשולחן 12')
        order = model.open_order(conn, 12)
        conn.commit()
        print('     נפתחה הזמנה %d.' % order.order_id)

        step('2. הוספת מנות')
        for dish_id, qty in ((1, 2), (2, 1)):
            dish = model.load_dish(conn, dish_id)
            res = order.add_line(dish, qty)
            conn.commit()
            print('     ' + res['message'])

        step('3. המנה שאזלה — המסלול החלופי משיעור 7')
        gone = [d for d in model.all_dishes(conn) if not d['available']]
        if gone:
            dish = model.load_dish(conn, gone[0]['dish_id'])
            res = order.add_line(dish, 1)
            conn.commit()
            print('     ' + res['message'])
        else:
            print('     (כל המנות זמינות בהדגמה הזאת)')

        step('4. בקשת חשבון — ההזמנה ננעלת')
        order.request_bill()
        conn.commit()
        print('     סכום לתשלום: %s' % money(order.total()))

        step('5. ניסיון להוסיף מנה אחרי הנעילה — אמור להיכשל')
        try:
            dish = model.load_dish(conn, 1)
            order.add_line(dish, 1)
            conn.commit()
            print('     !!! המנה נוספה — וזו תקלה. האילוץ לא נאכף.')
        except Forbidden as e:
            print('     נחסם כצפוי:  %s' % e)

        step('6. תשלום')
        res = order.pay('card', 'approve')
        conn.commit()
        print('     ' + res['message'])

        show_state(conn)

        print('')
        print('=' * 62)
        print('  וכל זה — בלי דפדפן, בלי HTML ובלי שורה אחת')
        print('  שהשתנתה ב-model.py.')
        print('=' * 62)
        print('')
    finally:
        conn.close()


# =====================================================================
#  מצב אינטראקטיבי
# =====================================================================
ACTIONS = """
  מה לעשות?
    1  הצג מצב            4  בקש חשבון
    2  פתח הזמנה          5  שלם
    3  הוסף מנה           6  אפס את ההדגמה
    q  יציאה
"""


def ask_int(prompt):
    raw = input(prompt).strip()
    if not raw.isdigit():
        raise Forbidden('צריך מספר.')
    return int(raw)


def interactive():
    # אם עוד אין מסד נתונים (הרצה ראשונה, או אחרי שמחקו את restaurant.db),
    # בונים אותו כאן. שלא כמו demo(), המצב האינטראקטיבי לא מאפס קובץ קיים —
    # מי שרוצה להתחיל נקי מוחק את restaurant.db או מריץ --demo.
    if not os.path.exists(model.DB_PATH):
        model.build_db()

    conn = model.connect()
    try:
        show_state(conn)
        while True:
            print(ACTIONS)
            choice = input('  > ').strip().lower()

            # כל ענף כאן הוא שתיים־שלוש שורות, בדיוק כמו ב-app.py:
            # לטעון עצם, לקרוא למתודה אחת, להדפיס. אין כאן כלל עסקי.
            try:
                if choice == 'q':
                    return
                elif choice == '1':
                    show_state(conn)
                elif choice == '2':
                    order = model.open_order(conn, ask_int('  מספר שולחן: '))
                    conn.commit()
                    print('  נפתחה הזמנה %d.' % order.order_id)
                elif choice == '3':
                    order = model.Order.load(conn, ask_int('  מספר הזמנה: '))
                    show_menu(conn)
                    dish = model.load_dish(conn, ask_int('  קוד מנה: '))
                    res = order.add_line(dish, ask_int('  כמות: '))
                    conn.commit()
                    print('  ' + res['message'])
                elif choice == '4':
                    order = model.Order.load(conn, ask_int('  מספר הזמנה: '))
                    order.request_bill()
                    conn.commit()
                    print('  סכום לתשלום: %s' % money(order.total()))
                elif choice == '5':
                    order = model.Order.load(conn, ask_int('  מספר הזמנה: '))
                    res = order.pay('card', 'approve')
                    conn.commit()
                    print('  ' + res['message'])
                elif choice == '6':
                    conn.close()
                    model.build_db()
                    conn = model.connect()
                    print('  ההדגמה אופסה.')
                else:
                    print('  לא הבנתי.')

            # Forbidden היא החריגה שהמודל זורק כשפעולה אסורה. התצוגה
            # רק מדפיסה אותה — היא לא יודעת *למה* זה אסור, וזה בסדר.
            except Forbidden as e:
                print('  נחסם:  %s' % e)
    finally:
        conn.close()


if __name__ == '__main__':
    if '--demo' in sys.argv:
        demo()
    else:
        print(__doc__.split('=====')[0])
        interactive()
