from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


class Space(db.Model):
    id = db.Column(db.String(64), primary_key=True)
    expires = db.Column(db.DateTime)


class Category(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String, unique=True, nullable=False)
    kind = db.Column(db.String, nullable=False)


class Record:
    id = db.Column(db.Integer, primary_key=True)
    space_id = db.Column(db.ForeignKey('space.id'), nullable=False, index=True)

    def data(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns
                if c.name != 'space_id'}


class Transaction(Record, db.Model):
    day = db.Column(db.String(10), nullable=False)
    name = db.Column(db.String, nullable=False)
    category_id = db.Column(db.ForeignKey('category.id'), nullable=False)
    category = db.relationship(Category)
    cents = db.Column(db.Integer, nullable=False)


class Budget(Record, db.Model):
    month = db.Column(db.String(7), nullable=False)
    category_id = db.Column(db.ForeignKey('category.id'), nullable=False)
    category = db.relationship(Category)
    cents = db.Column(db.Integer, nullable=False)
    __table_args__ = (db.UniqueConstraint('space_id', 'month', 'category_id'),)


class Goal(Record, db.Model):
    name = db.Column(db.String, nullable=False)
    cents = db.Column(db.Integer, nullable=False)
    saved = db.Column(db.Integer, nullable=False)


MODELS = {'transactions': Transaction, 'budgets': Budget, 'goals': Goal}
