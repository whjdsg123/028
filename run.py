from app import create_app, db
from app.models import User, Elderly
from datetime import date

app = create_app()

@app.shell_context_processor
def make_shell_context():
    return {'db': db, 'User': User, 'Elderly': Elderly}

@app.cli.command('init-db')
def init_db():
    db.create_all()
    print('数据库已初始化')

@app.cli.command('seed-data')
def seed_data():
    admin = User.query.filter_by(username='admin').first()
    if not admin:
        admin = User(
            username='admin',
            email='admin@nursing-home.com',
            role='admin',
            name='系统管理员'
        )
        admin.set_password('admin123')
        db.session.add(admin)
    
    doctor = User.query.filter_by(username='doctor1').first()
    if not doctor:
        doctor = User(
            username='doctor1',
            email='doctor1@nursing-home.com',
            role='doctor',
            name='张医生'
        )
        doctor.set_password('doctor123')
        db.session.add(doctor)
    
    nurse = User.query.filter_by(username='nurse1').first()
    if not nurse:
        nurse = User(
            username='nurse1',
            email='nurse1@nursing-home.com',
            role='nurse',
            name='李护工'
        )
        nurse.set_password('nurse123')
        db.session.add(nurse)
    
    staff = User.query.filter_by(username='staff1').first()
    if not staff:
        staff = User(
            username='staff1',
            email='staff1@nursing-home.com',
            role='staff',
            name='王行政'
        )
        staff.set_password('staff123')
        db.session.add(staff)
    
    db.session.commit()
    print('测试用户已创建: admin/admin123, doctor1/doctor123, nurse1/nurse123, staff1/staff123')

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
