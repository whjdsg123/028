import os

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'nursing-home-management-secret-key-2024'
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or 'sqlite:///nursing_home.db'
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    # 邮件配置
    MAIL_SERVER = 'smtp.example.com'
    MAIL_PORT = 587
    MAIL_USE_TLS = True
    MAIL_USERNAME = os.environ.get('MAIL_USERNAME') or 'your-email@example.com'
    MAIL_PASSWORD = os.environ.get('MAIL_PASSWORD') or 'your-password'
    
    # 护理等级配置
    CARE_LEVELS = {
        'level1': {'name': '一级护理', 'monthly_fee': 3000},
        'level2': {'name': '二级护理', 'monthly_fee': 4000},
        'level3': {'name': '三级护理', 'monthly_fee': 5000},
        'level4': {'name': '特护', 'monthly_fee': 8000}
    }
    
    # 设备预约优先级
    EQUIPMENT_PRIORITIES = {
        'critical': 1,  # 重症患者
        'high': 2,      # 高优先级
        'normal': 3     # 普通
    }
