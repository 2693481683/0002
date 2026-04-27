from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_login import LoginManager
from flask_mail import Mail
from config import Config

db = SQLAlchemy()
migrate = Migrate()
login_manager = LoginManager()
mail = Mail()

def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    mail.init_app(app)

    login_manager.login_view = 'auth.login'
    login_manager.login_message = '请先登录以访问此页面'

    from app.models import User

    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))

    from app.auth import bp as auth_bp
    app.register_blueprint(auth_bp, url_prefix='/auth')

    from app.main import bp as main_bp
    app.register_blueprint(main_bp)

    from app.purchase import bp as purchase_bp
    app.register_blueprint(purchase_bp, url_prefix='/purchase')

    from app.inventory import bp as inventory_bp
    app.register_blueprint(inventory_bp, url_prefix='/inventory')

    from app.dormitory import bp as dormitory_bp
    app.register_blueprint(dormitory_bp, url_prefix='/dormitory')

    from app.repair import bp as repair_bp
    app.register_blueprint(repair_bp, url_prefix='/repair')

    from app.asset import bp as asset_bp
    app.register_blueprint(asset_bp, url_prefix='/asset')

    from app.budget import bp as budget_bp
    app.register_blueprint(budget_bp, url_prefix='/budget')

    from app.inspection import bp as inspection_bp
    app.register_blueprint(inspection_bp, url_prefix='/inspection')

    from app.notification import bp as notification_bp
    app.register_blueprint(notification_bp, url_prefix='/notification')

    from app.residence import bp as residence_bp
    app.register_blueprint(residence_bp, url_prefix='/residence')

    from app.damage import bp as damage_bp
    app.register_blueprint(damage_bp, url_prefix='/damage')

    from app.violation import bp as violation_bp
    app.register_blueprint(violation_bp, url_prefix='/violation')

    from app.utility import bp as utility_bp
    app.register_blueprint(utility_bp, url_prefix='/utility')

    from app.wear import bp as wear_bp
    app.register_blueprint(wear_bp, url_prefix='/wear')

    return app
