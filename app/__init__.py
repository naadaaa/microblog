
import logging
from logging.handlers import SMTPHandler, RotatingFileHandler
import os

import sentry_sdk
from sentry_sdk.integrations.flask import FlaskIntegration

from flask import Flask, request, current_app
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_login import LoginManager, current_user
from flask_mail import Mail
from flask_moment import Moment
from flask_babel import Babel, lazy_gettext as _l
from elasticsearch import Elasticsearch
from redis import Redis
import rq

from config import Config


def get_locale():
    return request.accept_languages.best_match(
        current_app.config['LANGUAGES']
    )


db = SQLAlchemy()
migrate = Migrate()
login = LoginManager()
login.login_view = 'auth.login'
login.login_message = _l('Please log in to access this page.')
mail = Mail()
moment = Moment()
babel = Babel()


def register_blueprints(app):
    """Register all blueprints on the app."""
    from app.errors import bp as errors_bp
    app.register_blueprint(errors_bp)

    from app.auth import bp as auth_bp
    app.register_blueprint(auth_bp, url_prefix='/auth')

    from app.main import bp as main_bp
    app.register_blueprint(main_bp)

    from app.cli import bp as cli_bp
    app.register_blueprint(cli_bp)

    from app.api import bp as api_bp
    app.register_blueprint(api_bp, url_prefix='/api')


def get_mail_credentials(app):
    """Return the (username, password) tuple for the mail server, or None."""
    if app.config['MAIL_USERNAME'] or app.config['MAIL_PASSWORD']:
        return (app.config['MAIL_USERNAME'], app.config['MAIL_PASSWORD'])
    return None


def add_mail_handler(app):
    """Send error logs by email."""
    tls_options = () if app.config['MAIL_USE_TLS'] else None
    mail_handler = SMTPHandler(
        mailhost=(app.config['MAIL_SERVER'], app.config['MAIL_PORT']),
        fromaddr='no-reply@' + app.config['MAIL_SERVER'],
        toaddrs=app.config['ADMINS'],
        subject='Microblog Failure',
        credentials=get_mail_credentials(app),
        secure=tls_options
    )
    mail_handler.setLevel(logging.ERROR)
    app.logger.addHandler(mail_handler)


def add_stdout_handler(app):
    """Send logs to the console."""
    stream_handler = logging.StreamHandler()
    stream_handler.setLevel(logging.INFO)
    app.logger.addHandler(stream_handler)


def add_file_handler(app):
    """Write logs to logs/microblog.log."""
    if not os.path.exists('logs'):
        os.mkdir('logs')

    file_handler = RotatingFileHandler(
        'logs/microblog.log',
        maxBytes=10240,
        backupCount=10
    )
    file_handler.setFormatter(logging.Formatter(
        '%(asctime)s %(levelname)s: %(message)s '
        '[in %(pathname)s:%(lineno)d]'
    ))
    file_handler.setLevel(logging.INFO)
    app.logger.addHandler(file_handler)


def configure_logging(app):
    """Set up email, console or file logging depending on the config."""
    if app.config['MAIL_SERVER']:
        add_mail_handler(app)

    if app.config['LOG_TO_STDOUT']:
        add_stdout_handler(app)
    else:
        add_file_handler(app)

    app.logger.setLevel(logging.INFO)
    app.logger.info('Microblog startup')


def create_app(config_class=Config):
    """Create and configure the Flask application."""
    app = Flask(__name__)
    app.config.from_object(config_class)

    # Initialize Sentry for runtime error monitoring.
    sentry_sdk.init(
        dsn=os.getenv('SENTRY_DSN'),
        integrations=[FlaskIntegration()],
        traces_sample_rate=1.0,
        environment='lab'
    )

    # Initialize application extensions.
    db.init_app(app)
    migrate.init_app(app, db)
    login.init_app(app)
    mail.init_app(app)
    moment.init_app(app)
    babel.init_app(app, locale_selector=get_locale)

    app.elasticsearch = Elasticsearch(
        [app.config['ELASTICSEARCH_URL']]
    ) if app.config['ELASTICSEARCH_URL'] else None

    app.redis = Redis.from_url(app.config['REDIS_URL'])
    app.task_queue = rq.Queue(
        'microblog-tasks',
        connection=app.redis
    )

    # Add user context, tags, and navigation breadcrumbs to Sentry.
    @app.before_request
    def before_request():
        if current_user.is_authenticated:
            sentry_sdk.set_user({
                'id': str(current_user.id)
            })
        else:
            sentry_sdk.set_user(None)

        sentry_sdk.set_tag('version', 'v1.0-lab10')
        sentry_sdk.set_tag('environment', 'lab')

        sentry_sdk.add_breadcrumb(
            category='navigation',
            message=f'Accessing {request.path}',
            level='info'
        )

    # Register application blueprints.
    register_blueprints(app)

    if not app.debug and not app.testing:
        configure_logging(app)

    return app


from app import models
