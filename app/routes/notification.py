from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from app.models import Notification, TodoItem, Elderly, User, Medication, CarePlan, HealthRecord
from app import db, mail
from flask_mail import Message
from datetime import datetime, date, timedelta
from config import Config

notification = Blueprint('notification', __name__)

def send_email(recipient, subject, body):
    try:
        msg = Message(
            subject,
            sender=Config.MAIL_USERNAME,
            recipients=[recipient]
        )
        msg.body = body
        mail.send(msg)
        return True
    except Exception as e:
        print(f"邮件发送失败: {e}")
        return False

def create_notification(elderly_id=None, user_id=None, notification_type='system', 
                        title='', content='', priority='normal', scheduled_time=None,
                        sent_via='internal', related_type=None, related_id=None):
    notification = Notification(
        elderly_id=elderly_id,
        user_id=user_id,
        notification_type=notification_type,
        title=title,
        content=content,
        priority=priority,
        scheduled_time=scheduled_time,
        sent_via=sent_via,
        related_type=related_type,
        related_id=related_id
    )
    
    db.session.add(notification)
    db.session.commit()
    
    if sent_via in ['email', 'both'] and user_id:
        user = User.query.get(user_id)
        if user and user.email:
            send_email(user.email, title, content)
            notification.is_sent = True
            notification.sent_at = datetime.utcnow()
            db.session.commit()
    
    return notification

def create_todo(user_id, title, description='', priority='normal', due_date=None,
                related_type=None, related_id=None, elderly_id=None):
    todo = TodoItem(
        user_id=user_id,
        elderly_id=elderly_id,
        title=title,
        description=description,
        priority=priority,
        due_date=due_date,
        related_type=related_type,
        related_id=related_id
    )
    
    db.session.add(todo)
    db.session.commit()
    
    create_notification(
        user_id=user_id,
        elderly_id=elderly_id,
        notification_type='todo',
        title=f'新待办: {title}',
        content=description,
        priority=priority,
        related_type=related_type,
        related_id=related_id
    )
    
    return todo

@notification.route('/')
@login_required
def list():
    is_read_filter = request.args.get('is_read', 'false')
    type_filter = request.args.get('type', '')
    page = request.args.get('page', 1, type=int)
    
    query = Notification.query.filter_by(user_id=current_user.id)
    
    if is_read_filter == 'false':
        query = query.filter_by(is_read=False)
    elif is_read_filter == 'true':
        query = query.filter_by(is_read=True)
    
    if type_filter:
        query = query.filter_by(notification_type=type_filter)
    
    pagination = query.order_by(Notification.created_at.desc()).paginate(
        page=page, per_page=20, error_out=False
    )
    
    unread_count = Notification.query.filter_by(
        user_id=current_user.id,
        is_read=False
    ).count()
    
    return render_template('notification/list.html',
        notifications=pagination.items,
        pagination=pagination,
        is_read_filter=is_read_filter,
        type_filter=type_filter,
        unread_count=unread_count
    )

@notification.route('/<int:notification_id>')
@login_required
def detail(notification_id):
    notification_info = Notification.query.get_or_404(notification_id)
    
    if notification_info.user_id != current_user.id and current_user.role != 'admin':
        flash('您没有权限查看此通知')
        return redirect(url_for('notification.list'))
    
    if not notification_info.is_read:
        notification_info.is_read = True
        notification_info.read_at = datetime.utcnow()
        db.session.commit()
    
    elderly = Elderly.query.get(notification_info.elderly_id) if notification_info.elderly_id else None
    
    return render_template('notification/detail.html',
        notification=notification_info,
        elderly=elderly
    )

@notification.route('/mark-read/<int:notification_id>', methods=['POST'])
@login_required
def mark_read(notification_id):
    notification_info = Notification.query.get_or_404(notification_id)
    
    if notification_info.user_id != current_user.id and current_user.role != 'admin':
        flash('您没有权限操作此通知')
        return redirect(url_for('notification.list'))
    
    notification_info.is_read = True
    notification_info.read_at = datetime.utcnow()
    db.session.commit()
    
    return redirect(url_for('notification.list'))

@notification.route('/mark-all-read', methods=['POST'])
@login_required
def mark_all_read():
    notifications = Notification.query.filter_by(
        user_id=current_user.id,
        is_read=False
    ).all()
    
    for n in notifications:
        n.is_read = True
        n.read_at = datetime.utcnow()
    
    db.session.commit()
    flash(f'已将 {len(notifications)} 条通知标记为已读')
    
    return redirect(url_for('notification.list'))

@notification.route('/todos')
@login_required
def todos():
    status_filter = request.args.get('status', 'pending')
    priority_filter = request.args.get('priority', '')
    page = request.args.get('page', 1, type=int)
    
    query = TodoItem.query.filter_by(user_id=current_user.id)
    
    if status_filter:
        query = query.filter_by(status=status_filter)
    if priority_filter:
        query = query.filter_by(priority=priority_filter)
    
    pagination = query.order_by(
        TodoItem.priority.desc() if priority_filter else TodoItem.due_date.asc(),
        TodoItem.created_at.desc()
    ).paginate(page=page, per_page=20, error_out=False)
    
    pending_count = TodoItem.query.filter_by(
        user_id=current_user.id,
        status='pending'
    ).count()
    
    return render_template('notification/todos.html',
        todos=pagination.items,
        pagination=pagination,
        status_filter=status_filter,
        priority_filter=priority_filter,
        pending_count=pending_count
    )

@notification.route('/todo/<int:todo_id>')
@login_required
def todo_detail(todo_id):
    todo = TodoItem.query.get_or_404(todo_id)
    
    if todo.user_id != current_user.id and current_user.role != 'admin':
        flash('您没有权限查看此待办')
        return redirect(url_for('notification.todos'))
    
    elderly = Elderly.query.get(todo.elderly_id) if todo.elderly_id else None
    
    return render_template('notification/todo_detail.html',
        todo=todo,
        elderly=elderly
    )

@notification.route('/todo/create', methods=['GET', 'POST'])
@login_required
def create_todo_view():
    if request.method == 'POST':
        due_date = None
        if request.form.get('due_date'):
            due_date = datetime.strptime(request.form.get('due_date'), '%Y-%m-%d %H:%M')
        
        new_todo = create_todo(
            user_id=current_user.id,
            title=request.form.get('title'),
            description=request.form.get('description', ''),
            priority=request.form.get('priority', 'normal'),
            due_date=due_date,
            elderly_id=request.form.get('elderly_id', type=int)
        )
        
        flash('待办事项创建成功')
        return redirect(url_for('notification.todo_detail', todo_id=new_todo.id))
    
    return render_template('notification/create_todo.html')

@notification.route('/todo/<int:todo_id>/complete', methods=['POST'])
@login_required
def complete_todo(todo_id):
    todo = TodoItem.query.get_or_404(todo_id)
    
    if todo.user_id != current_user.id and current_user.role != 'admin':
        flash('您没有权限操作此待办')
        return redirect(url_for('notification.todos'))
    
    todo.status = 'completed'
    todo.completed_at = datetime.utcnow()
    db.session.commit()
    
    flash('待办事项已完成')
    return redirect(url_for('notification.todo_detail', todo_id=todo_id))

@notification.route('/todo/<int:todo_id>/cancel', methods=['POST'])
@login_required
def cancel_todo(todo_id):
    todo = TodoItem.query.get_or_404(todo_id)
    
    if todo.user_id != current_user.id and current_user.role != 'admin':
        flash('您没有权限操作此待办')
        return redirect(url_for('notification.todos'))
    
    todo.status = 'cancelled'
    db.session.commit()
    
    flash('待办事项已取消')
    return redirect(url_for('notification.todos'))

@notification.route('/schedule/medication-reminder')
@login_required
def schedule_medication_reminders():
    today = date.today()
    
    medications = Medication.query.filter_by(
        status='active'
    ).all()
    
    created_count = 0
    for med in medications:
        elderly = Elderly.query.get(med.elderly_id)
        if not elderly or elderly.status != 'active':
            continue
        
        reminder_time = datetime.combine(today, datetime.min.time().replace(hour=8, minute=0))
        
        create_notification(
            elderly_id=med.elderly_id,
            notification_type='medication',
            title=f'用药提醒: {med.name}',
            content=f'请为 {elderly.name} 准备用药：{med.name}，剂量：{med.dosage}，用法：{med.frequency}',
            priority='high',
            scheduled_time=reminder_time,
            sent_via='internal',
            related_type='medication',
            related_id=med.id
        )
        
        nurses = User.query.filter_by(role='nurse').all()
        for nurse in nurses:
            create_todo(
                user_id=nurse.id,
                title=f'给药任务: {elderly.name} - {med.name}',
                description=f'剂量：{med.dosage}，频率：{med.frequency}，给药途径：{med.administration_route}',
                priority='high',
                due_date=reminder_time + timedelta(hours=1),
                elderly_id=med.elderly_id,
                related_type='medication',
                related_id=med.id
            )
        
        created_count += 1
    
    flash(f'已创建 {created_count} 个用药提醒和待办事项')
    return redirect(url_for('notification.list'))

@notification.route('/schedule/examination-reminder')
@login_required
def schedule_examination_reminders():
    today = date.today()
    next_week = today + timedelta(days=7)
    
    elderly_list = Elderly.query.filter_by(status='active').all()
    
    created_count = 0
    for elderly in elderly_list:
        latest_record = HealthRecord.query.filter_by(
            elderly_id=elderly.id
        ).order_by(HealthRecord.record_date.desc()).first()
        
        should_remind = False
        if not latest_record:
            should_remind = True
        else:
            days_since = (today - latest_record.record_date.date()).days
            if days_since >= 7:
                should_remind = True
        
        if should_remind:
            reminder_time = datetime.combine(next_week, datetime.min.time().replace(hour=9, minute=0))
            
            create_notification(
                elderly_id=elderly.id,
                notification_type='examination',
                title=f'体检提醒: {elderly.name}',
                content=f'请为 {elderly.name} 安排常规健康检查',
                priority='normal',
                scheduled_time=reminder_time,
                sent_via='internal'
            )
            
            staff = User.query.filter_by(role='staff').all()
            for user in staff:
                create_todo(
                    user_id=user.id,
                    title=f'安排体检: {elderly.name}',
                    description=f'该老人已有超过7天未进行健康检查，请安排体检',
                    priority='normal',
                    due_date=reminder_time,
                    elderly_id=elderly.id
                )
            
            created_count += 1
    
    flash(f'已创建 {created_count} 个体检提醒和待办事项')
    return redirect(url_for('notification.list'))

@notification.route('/visit/<int:elderly_id>/create', methods=['POST'])
@login_required
def create_visit_reminder(elderly_id):
    elderly = Elderly.query.get_or_404(elderly_id)
    
    visit_date = request.form.get('visit_date')
    visit_time = request.form.get('visit_time')
    visitor_name = request.form.get('visitor_name')
    visitor_relation = request.form.get('visitor_relation')
    
    if not all([visit_date, visit_time, visitor_name]):
        flash('请填写完整的探视预约信息')
        return redirect(request.referrer or url_for('elderly.detail', elderly_id=elderly_id))
    
    scheduled_dt = datetime.strptime(f'{visit_date} {visit_time}', '%Y-%m-%d %H:%M')
    reminder_dt = scheduled_dt - timedelta(hours=2)
    
    create_notification(
        elderly_id=elderly_id,
        notification_type='visit',
        title=f'探视预约: {elderly.name}',
        content=f'探视者: {visitor_name}（{visitor_relation}），时间: {visit_date} {visit_time}',
        priority='normal',
        scheduled_time=reminder_dt,
        sent_via='both'
    )
    
    staff = User.query.filter_by(role='staff').all()
    for user in staff:
        create_todo(
            user_id=user.id,
            title=f'准备探视: {elderly.name}',
            content=f'探视者: {visitor_name}（{visitor_relation}），时间: {visit_date} {visit_time}',
            priority='normal',
            due_date=scheduled_dt - timedelta(minutes=30),
            elderly_id=elderly_id
        )
    
    flash('探视预约已创建，提醒已设置')
    return redirect(url_for('elderly.detail', elderly_id=elderly_id))

@notification.route('/api/unread-count')
@login_required
def get_unread_count():
    count = Notification.query.filter_by(
        user_id=current_user.id,
        is_read=False
    ).count()
    
    pending_todos = TodoItem.query.filter_by(
        user_id=current_user.id,
        status='pending'
    ).count()
    
    return jsonify({
        'unread_notifications': count,
        'pending_todos': pending_todos
    })

@notification.route('/api/recent')
@login_required
def get_recent():
    limit = request.args.get('limit', 5, type=int)
    
    notifications = Notification.query.filter_by(
        user_id=current_user.id
    ).order_by(Notification.created_at.desc()).limit(limit).all()
    
    return jsonify([{
        'id': n.id,
        'title': n.title,
        'content': n.content[:100] if n.content else '',
        'type': n.notification_type,
        'priority': n.priority,
        'is_read': n.is_read,
        'created_at': n.created_at.isoformat()
    } for n in notifications])
