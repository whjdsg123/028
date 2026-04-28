from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from flask_mail import Mail
from config import Config

db = SQLAlchemy()
login_manager = LoginManager()
login_manager.login_view = 'auth.login'
login_manager.login_message = '请先登录以访问此页面'
mail = Mail()

def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)
    
    app.config['SCHEDULER_API_ENABLED'] = True
    
    db.init_app(app)
    login_manager.init_app(app)
    mail.init_app(app)
    
    from app.routes.main import main as main_blueprint
    app.register_blueprint(main_blueprint)
    
    from app.routes.auth import auth as auth_blueprint
    app.register_blueprint(auth_blueprint, url_prefix='/auth')
    
    from app.routes.elderly import elderly as elderly_blueprint
    app.register_blueprint(elderly_blueprint, url_prefix='/elderly')
    
    from app.routes.assessment import assessment as assessment_blueprint
    app.register_blueprint(assessment_blueprint, url_prefix='/assessment')
    
    from app.routes.care_plan import care_plan as care_plan_blueprint
    app.register_blueprint(care_plan_blueprint, url_prefix='/care-plan')
    
    from app.routes.health import health as health_blueprint
    app.register_blueprint(health_blueprint, url_prefix='/health')
    
    from app.routes.budget import budget as budget_blueprint
    app.register_blueprint(budget_blueprint, url_prefix='/budget')
    
    from app.routes.claim import claim as claim_blueprint
    app.register_blueprint(claim_blueprint, url_prefix='/claim')
    
    from app.routes.equipment import equipment as equipment_blueprint
    app.register_blueprint(equipment_blueprint, url_prefix='/equipment')
    
    from app.routes.notification import notification as notification_blueprint
    app.register_blueprint(notification_blueprint, url_prefix='/notification')
    
    with app.app_context():
        db.create_all()
    
    from app.services.scheduler import init_scheduler
    init_scheduler(app)
    
    return app
