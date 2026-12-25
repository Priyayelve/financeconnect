import os
import secrets
from datetime import timedelta
from pathlib import Path
from flask import Flask
from sqlalchemy import event
from .models import db
from .seed import initialize


def create_app(config=None):
    app = Flask(__name__, template_folder='../templates', static_folder='../static')
    app.config.update(FINANCE_ENV=os.getenv('FINANCE_ENV', 'local'),
                      HOST_LIST=os.getenv('TRUSTED_HOSTS', ''),
                      RENDER_HOST=os.getenv('RENDER_EXTERNAL_HOSTNAME', ''),
                      SESSION_COOKIE_NAME='financeconnect',
                      SESSION_REFRESH_EACH_REQUEST=False,
                      MAX_SANDBOXES=200, MAX_RECORDS=2000,
                      SQLALCHEMY_DATABASE_URI='sqlite:///finance.db',
                      SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax',
                      SESSION_COOKIE_SECURE=os.getenv('HTTPS_ONLY') == '1',
                      PERMANENT_SESSION_LIFETIME=timedelta(days=1),
                      MAX_CONTENT_LENGTH=16384, SECRET_KEY=os.getenv('SECRET_KEY'))
    app.config.update(config or {})
    if app.config['FINANCE_ENV'] not in ('local', 'production'):
        raise RuntimeError('FINANCE_ENV must be local or production.')
    if app.config['FINANCE_ENV'] == 'production':
        hosts = [h.strip() for h in app.config['HOST_LIST'].split(',') if h.strip()]
        if app.config['RENDER_HOST']:
            hosts.append(app.config['RENDER_HOST'])
        if not hosts or len((app.secret_key or '').strip()) < 32 or app.debug:
            raise RuntimeError('Production requires a trusted hostname, a long SECRET_KEY and debug off.')
        app.config.update(TRUSTED_HOSTS=hosts, SESSION_COOKIE_SECURE=True,
                          SESSION_COOKIE_NAME='__Host-financeconnect')
    if not app.secret_key:
        folder = Path(app.instance_path)
        folder.mkdir(exist_ok=True)
        key = folder / 'session.key'
        if not key.exists():
            key.touch(mode=0o600, exist_ok=False)
            key.write_text(secrets.token_hex(32))
        app.secret_key = key.read_text()
    db.init_app(app)
    with app.app_context():
        @event.listens_for(db.engine, 'connect')
        def foreign_keys(connection, _):
            connection.execute('PRAGMA foreign_keys=ON')
        initialize()
        # Render can preload Gunicorn. Keep SQLite connections out of forked workers.
        if db.engine.url.database not in (None, '', ':memory:'):
            db.session.remove()
            db.engine.dispose()
    from .routes import api
    app.register_blueprint(api)
    return app
