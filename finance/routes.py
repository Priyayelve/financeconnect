import csv
import io
import secrets
from datetime import date, datetime, timedelta
from decimal import Decimal
from flask import Blueprint, Response, current_app, g, jsonify, render_template, request, session
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from werkzeug.exceptions import HTTPException

from .calculations import amortize, integer
from .models import db, Space, Category, MODELS, Transaction, Budget, Goal

api = Blueprint('finance', __name__)


@api.before_request
def identify():
    writing = request.method in ('POST', 'PUT', 'DELETE')
    if writing:
        token = request.headers.get('X-CSRF-Token', '')
        expected = session.get('csrf', '')
        if not expected or not secrets.compare_digest(token.encode(), expected.encode()):
            return jsonify(error='Session changed. Reload this page.'), 403
        if request.endpoint != 'finance.loan':
            # Serialize SQLite ownership checks and mutations, including quota checks.
            db.session.execute(text('BEGIN IMMEDIATE'))
    now = datetime.utcnow()
    space = db.session.get(Space, session['space']) if 'space' in session else None
    # A signed cookie can outlive the temporary SQLite file on Render.
    if 'space' in session and (not space or not space.expires or space.expires <= now):
        session.clear()
        space = None
        if writing:
            return jsonify(error='Sandbox expired or reset. Start a new sandbox.', reset=True), 403
    g.owner = space.id if space else 'demo'
    creates_copy = request.endpoint == 'finance.sandbox' and request.method == 'POST'
    if writing and g.owner == 'demo' and not creates_copy and request.endpoint != 'finance.loan':
        return jsonify(error='Start a sandbox to edit records.'), 403


@api.after_app_request
def headers(response):
    if current_app.config['FINANCE_ENV'] == 'production':
        response.headers['Strict-Transport-Security'] = 'max-age=31536000'
    response.headers.update({'Referrer-Policy': 'no-referrer', 'X-Frame-Options': 'DENY',
                             'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff',
                             'Content-Security-Policy': "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"})
    return response


@api.errorhandler(HTTPException)
def http_error(exc):
    return jsonify(error=exc.description), exc.code


@api.errorhandler(ValueError)
def invalid(exc):
    return jsonify(error=str(exc)), 400


@api.route('/')
def home():
    return render_template('index.html')


def records(model):
    return model.query.filter_by(space_id=g.owner)


@api.get('/api/state')
def state():
    session.setdefault('csrf', secrets.token_hex(32))
    categories = [dict(id=c.id, name=c.name, kind=c.kind) for c in Category.query.all()]
    return jsonify(csrf=session['csrf'], demo=g.owner == 'demo', categories=categories,
                   today=date.today().isoformat(),
                   **{key: [r.data() for r in records(model)] for key, model in MODELS.items()})


@api.route('/api/sandbox', methods=['POST', 'DELETE'])
def sandbox():
    expired = Space.expires <= datetime.utcnow()
    if request.method == 'DELETE':
        expired = expired | (Space.id == g.owner)
    removable = db.select(Space.id).where(expired, Space.id != 'demo')
    for model in MODELS.values():
        model.query.filter(model.space_id.in_(removable)).delete(synchronize_session=False)
    Space.query.filter(expired, Space.id != 'demo').delete(synchronize_session=False)
    if request.method == 'POST':
        if Space.query.filter(Space.id != 'demo').count() >= current_app.config['MAX_SANDBOXES']:
            return jsonify(error='Sandbox capacity reached. Try again later.'), 429
        if g.owner != 'demo':
            return jsonify(error='Sandbox already active.'), 409
        owner = secrets.token_hex(32)
        db.session.add(Space(id=owner, expires=datetime.utcnow() + timedelta(days=1)))
        db.session.flush()
        for model in MODELS.values():
            for row in records(model).all():
                fields = row.data()
                del fields['id']
                db.session.add(model(space_id=owner, **fields))
    db.session.commit()
    session.clear()
    if request.method == 'POST':
        session.permanent = True
        session['space'] = owner
    return '', 204


def payload():
    data = request.get_json()
    if not isinstance(data, dict):
        raise ValueError('Expected a JSON object.')
    return data


def validate(model, data):
    fields = {'cents': integer(data.get('cents'))}
    if model in (Goal, Transaction):
        name = data.get('name')
        if not isinstance(name, str) or not 1 <= len(name.strip()) <= 80 or not name.isprintable():
            raise ValueError('Enter a name with 1–80 printable characters.')
        fields['name'] = name.strip()
    if model == Goal:
        fields['saved'] = integer(data.get('saved'), 0, fields['cents'])
    else:
        cat = db.session.get(Category, integer(data.get('category_id')))
        if not cat or (model == Budget and cat.kind != 'expense'):
            raise ValueError('Choose a valid category.')
        fields['category_id'] = cat.id
        key = 'month' if model == Budget else 'day'
        value = data.get(key)
        if not isinstance(value, str):
            raise ValueError('Choose a date.')
        iso = value + '-01' if key == 'month' else value
        if date.fromisoformat(iso).isoformat() != iso:
            raise ValueError('Choose a valid date.')
        fields[key] = value
    return fields


@api.route('/api/<resource>', methods=['GET', 'POST'])
@api.route('/api/<resource>/<int:item>', methods=['GET', 'PUT', 'DELETE'])
def manage(resource, item=None):
    model = MODELS.get(resource)
    if not model:
        return jsonify(error='Unknown collection.'), 404
    if item is not None:
        if item > 2**63-1:
            raise ValueError('Invalid record ID.')
        row = records(model).filter_by(id=item).first_or_404()
    if request.method in ('GET', 'HEAD'):
        return jsonify(row.data() if item is not None else [r.data() for r in records(model)])
    if request.method == 'DELETE':
        db.session.delete(row)
        db.session.commit()
        return '', 204
    fields = validate(model, payload())
    if item is None:
        if records(model).count() >= current_app.config['MAX_RECORDS']:
            return jsonify(error='Record limit reached for this collection.'), 429
        row = model(space_id=g.owner)
        db.session.add(row)
    for key, value in fields.items():
        setattr(row, key, value)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify(error='This category already has a budget for that month.'), 409
    return jsonify(row.data()), 201 if item is None else 200


@api.post('/api/loan')
def loan():
    return jsonify(amortize(payload()))


@api.get('/api/report.csv')
def report():
    month = request.args.get('month', '')
    if date.fromisoformat(month + '-01').isoformat() != month + '-01':
        raise ValueError('Expected YYYY-MM.')
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['Date', 'Description', 'Category', 'Type', 'USD'])
    for row in records(Transaction).filter(Transaction.day.startswith(month)).order_by(Transaction.day):
        label = "'" + row.name if row.name.startswith(('=', '+', '-', '@')) else row.name
        writer.writerow([row.day, label, row.category.name, row.category.kind,
                         f'{Decimal(row.cents)/100:.2f}'])
    return Response(output.getvalue(), mimetype='text/csv',
                    headers={'Content-Disposition': f'attachment; filename=finance-{month}.csv'})
