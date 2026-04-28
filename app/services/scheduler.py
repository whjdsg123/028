from flask_apscheduler import APScheduler
from app import db
from app.services import (
    create_monthly_budgets_for_all,
    generate_medication_reminders,
    generate_examination_reminders
)
from datetime import datetime

scheduler = APScheduler()

def scheduled_monthly_budget():
    try:
        result = create_monthly_budgets_for_all()
        print(f"[{datetime.now()}] 月度预算定时任务执行完成: 创建 {result['created_count']}, 跳过 {result['skipped_count']}")
    except Exception as e:
        print(f"[{datetime.now()}] 月度预算定时任务执行失败: {e}")

def scheduled_medication_reminder():
    try:
        result = generate_medication_reminders()
        print(f"[{datetime.now()}] 用药提醒定时任务执行完成: {result['message']}")
    except Exception as e:
        print(f"[{datetime.now()}] 用药提醒定时任务执行失败: {e}")

def scheduled_examination_reminder():
    try:
        result = generate_examination_reminders()
        print(f"[{datetime.now()}] 体检提醒定时任务执行完成: {result['message']}")
    except Exception as e:
        print(f"[{datetime.now()}] 体检提醒定时任务执行失败: {e}")

def init_scheduler(app):
    if not scheduler.running:
        scheduler.init_app(app)
        
        scheduler.add_job(
            id='monthly_budget_creation',
            func=scheduled_monthly_budget,
            trigger='cron',
            day=1,
            hour=0,
            minute=1
        )
        
        scheduler.add_job(
            id='daily_medication_reminder',
            func=scheduled_medication_reminder,
            trigger='cron',
            hour=7,
            minute=30
        )
        
        scheduler.add_job(
            id='daily_examination_reminder',
            func=scheduled_examination_reminder,
            trigger='cron',
            hour=8,
            minute=0
        )
        
        scheduler.add_job(
            id='afternoon_medication_reminder',
            func=scheduled_medication_reminder,
            trigger='cron',
            hour=12,
            minute=0
        )
        
        scheduler.add_job(
            id='evening_medication_reminder',
            func=scheduled_medication_reminder,
            trigger='cron',
            hour=18,
            minute=0
        )
        
        scheduler.start()
        print(f"[{datetime.now()}] 定时任务调度器已启动")
        print(f"  - 月度预算创建: 每月1日 00:01")
        print(f"  - 早间用药提醒: 每天 07:30")
        print(f"  - 午间用药提醒: 每天 12:00")
        print(f"  - 晚间用药提醒: 每天 18:00")
        print(f"  - 体检提醒: 每天 08:00")
    
    return scheduler

def get_jobs_info():
    jobs = []
    for job in scheduler.get_jobs():
        jobs.append({
            'id': job.id,
            'name': job.name,
            'next_run_time': job.next_run_time.isoformat() if job.next_run_time else None,
            'trigger': str(job.trigger)
        })
    return jobs
