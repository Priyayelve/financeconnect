from datetime import date, timedelta
from .models import db, Space, Category, Transaction, Budget, Goal


def initialize():
    db.create_all()
    if db.session.get(Space, 'demo'):
        return
    db.session.add(Space(id='demo'))
    names = ['Salary', 'Freelance', 'Housing', 'Groceries', 'Transport',
             'Dining', 'Utilities', 'Shopping', 'Leisure', 'Other']
    for i, name in enumerate(names, 1):
        db.session.add(Category(id=i, name=name, kind='income' if i <= 2 else 'expense'))
    db.session.flush()
    month = date.today().replace(day=1)
    for offset in range(12):
        key = month.isoformat()[:7]
        entries = [
            (1, 'Northwind Studio', 1, 624000),
            (2, 'Juniper Heights Rent', 3, 185000),
            (3, 'Willow Market', 4, 16328),
            (5, 'Metro Transit', 5, 9800),
            (6, 'Bluebird Café', 6, 4285),
            (8, 'Aspen Energy', 7, 14760),
            (10, 'Pine & Paper', 8, 8460),
            (12, 'Orchard Design Co.', 2, 142000),
            (14, 'Hilltop Cinema', 9, 3600),
            (16, 'Fresh Harvest', 4, 21593),
            (18, 'Copper Kitchen', 6, 9340),
            (20, 'Summit Outfitters', 8, 16795),
            (22, 'Cedar Foods', 4, 12465),
            (24, 'Lakeside Bistro', 6, 6870)]
        for day, name, cat, amount in entries:
            if cat not in (1, 3):
                amount = amount * [100, 83, 125, 94, 115, 76][offset % 6] // 100
            db.session.add(Transaction(space_id='demo', day=f'{key}-{day:02}',
                                       name=name, category_id=cat, cents=amount))
        for cat, amount in enumerate([1850, 600, 200, 190, 250, 350, 150], 3):
            db.session.add(Budget(space_id='demo', month=key, category_id=cat, cents=amount*100))
        month = (month - timedelta(days=1)).replace(day=1)
    for name, target, saved in [('Emergency fund', 15000, 9750),
                                ('Japan trip', 5000, 2100), ('New car', 24000, 6300)]:
        db.session.add(Goal(space_id='demo', name=name, cents=target*100, saved=saved*100))
    db.session.commit()
