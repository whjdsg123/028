from datetime import datetime, date, timedelta
from app import db
from app.models import Elderly, BudgetRecord, CarePlan, User, Notification, TodoItem, HealthRecord, Medication, Assessment
from config import Config
import qrcode
import io
import base64

def get_care_level_fee(care_level):
    if care_level in Config.CARE_LEVELS:
        return Config.CARE_LEVELS[care_level]['monthly_fee']
    return 3000

def generate_qr_code(data):
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_L,
        box_size=10,
        border=4,
    )
    qr.add_data(data)
    qr.make(fit=True)
    
    img = qr.make_image(fill_color="black", back_color="white")
    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    buffer.seek(0)
    
    return base64.b64encode(buffer.getvalue()).decode('utf-8')

def generate_equipment_qr_code(equipment_id, serial_number):
    qr_data = f"EQUIPMENT:{equipment_id}:{serial_number}:{datetime.utcnow().timestamp()}"
    return generate_qr_code(qr_data)

def create_monthly_budget_for_elderly(elderly_id, year=None, month=None):
    elderly = Elderly.query.get(elderly_id)
    if not elderly or elderly.status != 'active':
        return False, f"老人 {elderly_id} 不存在或已退住"
    
    today = date.today()
    target_year = year if year else today.year
    target_month = month if month else today.month
    
    existing = BudgetRecord.query.filter_by(
        elderly_id=elderly_id,
        year=target_year,
        month=target_month
    ).first()
    
    if existing:
        return False, f"{target_year}年{target_month}月预算已存在"
    
    monthly_fee = get_care_level_fee(elderly.care_level)
    
    new_budget = BudgetRecord(
        elderly_id=elderly_id,
        year=target_year,
        month=target_month,
        care_level=elderly.care_level,
        monthly_fee=monthly_fee,
        other_fees=0,
        total_fee=monthly_fee,
        paid_amount=0,
        remaining_amount=monthly_fee,
        status='frozen',
        locked_at=datetime.utcnow()
    )
    
    db.session.add(new_budget)
    db.session.commit()
    
    return True, f"{target_year}年{target_month}月预算已创建并冻结，月度护理费: ¥{monthly_fee}"

def create_monthly_budgets_for_all():
    today = date.today()
    active_elderly = Elderly.query.filter_by(status='active').all()
    
    created_count = 0
    skipped_count = 0
    messages = []
    
    for elderly in active_elderly:
        success, message = create_monthly_budget_for_elderly(elderly.id, today.year, today.month)
        if success:
            created_count += 1
            messages.append(f"{elderly.name}: {message}")
        else:
            skipped_count += 1
    
    return {
        'created_count': created_count,
        'skipped_count': skipped_count,
        'messages': messages
    }

def update_care_plan_after_assessment(assessment_id):
    assessment = Assessment.query.get(assessment_id)
    if not assessment or assessment.status != 'approved':
        return False, "评估不存在或未通过审核"
    
    elderly = Elderly.query.get(assessment.elderly_id)
    if not elderly:
        return False, "老人不存在"
    
    if assessment.recommended_care_level:
        elderly.care_level = assessment.recommended_care_level
        
        today = date.today()
        current_budget = BudgetRecord.query.filter_by(
            elderly_id=elderly.id,
            year=today.year,
            month=today.month
        ).first()
        
        if current_budget:
            new_fee = get_care_level_fee(assessment.recommended_care_level)
            if new_fee != current_budget.monthly_fee:
                current_budget.care_level = assessment.recommended_care_level
                old_fee = current_budget.monthly_fee
                current_budget.monthly_fee = new_fee
                current_budget.total_fee = new_fee + current_budget.other_fees
                current_budget.remaining_amount = current_budget.total_fee - current_budget.paid_amount
                
                if current_budget.remaining_amount <= 0 and current_budget.status == 'active':
                    current_budget.status = 'arrears'
                elif current_budget.remaining_amount > 0 and current_budget.status == 'arrears':
                    current_budget.status = 'active'
    
    old_plan = CarePlan.query.filter_by(
        elderly_id=elderly.id,
        status='active'
    ).first()
    
    new_plan = CarePlan(
        elderly_id=elderly.id,
        doctor_id=assessment.approved_by,
        start_date=date.today(),
        status='active',
        daily_care=assessment.physical_ability,
        dietary_requirements=assessment.nutritional_status,
        psychological_care=assessment.psychological_status,
        special_notes=f"根据评估 #{assessment.id} 自动创建的护理计划\n"
                      f"身体能力评估: {assessment.physical_ability or '-'}\n"
                      f"认知水平: {assessment.cognitive_level or '-'}\n"
                      f"日常活动: {assessment.daily_activity or '-'}\n"
                      f"医疗史: {assessment.medical_history or '-'}\n"
                      f"过敏史: {assessment.allergic_history or '-'}"
    )
    
    if old_plan:
        old_plan.status = 'completed'
        old_plan.end_date = date.today()
        new_plan.daily_care = old_plan.daily_care
        new_plan.medication_schedule = old_plan.medication_schedule
        new_plan.rehabilitation_plan = old_plan.rehabilitation_plan
        new_plan.dietary_requirements = old_plan.dietary_requirements
        new_plan.psychological_care = old_plan.psychological_care
    
    db.session.add(new_plan)
    db.session.commit()
    
    return True, f"护理计划已根据评估更新，新护理等级: {assessment.recommended_care_level or '未指定'}"

def generate_medication_reminders():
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
        
        existing = Notification.query.filter(
            Notification.elderly_id == med.elderly_id,
            Notification.notification_type == 'medication',
            Notification.title == f'用药提醒: {med.name}',
            db.func.date(Notification.created_at) == today
        ).first()
        
        if not existing:
            notification = Notification(
                elderly_id=med.elderly_id,
                notification_type='medication',
                title=f'用药提醒: {med.name}',
                content=f'请为 {elderly.name} 准备用药：{med.name}，剂量：{med.dosage}，用法：{med.frequency}',
                priority='high',
                scheduled_time=reminder_time,
                sent_via='internal'
            )
            db.session.add(notification)
            
            nurses = User.query.filter_by(role='nurse').all()
            for nurse in nurses:
                existing_todo = TodoItem.query.filter(
                    TodoItem.user_id == nurse.id,
                    TodoItem.elderly_id == med.elderly_id,
                    TodoItem.title == f'给药任务: {elderly.name} - {med.name}',
                    db.func.date(TodoItem.created_at) == today
                ).first()
                
                if not existing_todo:
                    todo = TodoItem(
                        user_id=nurse.id,
                        elderly_id=med.elderly_id,
                        title=f'给药任务: {elderly.name} - {med.name}',
                        description=f'剂量：{med.dosage}，频率：{med.frequency}，给药途径：{med.administration_route}',
                        priority='high',
                        due_date=reminder_time + timedelta(hours=1),
                        related_type='medication',
                        related_id=med.id
                    )
                    db.session.add(todo)
            
            created_count += 1
    
    db.session.commit()
    
    return {
        'created_count': created_count,
        'message': f'已创建 {created_count} 个用药提醒和待办事项'
    }

def generate_examination_reminders():
    today = date.today()
    
    elderly_list = Elderly.query.filter_by(status='active').all()
    
    created_count = 0
    
    for elderly in elderly_list:
        latest_record = HealthRecord.query.filter_by(
            elderly_id=elderly.id
        ).order_by(HealthRecord.record_date.desc()).first()
        
        should_remind = False
        days_since = 0
        
        if not latest_record:
            should_remind = True
        else:
            days_since = (today - latest_record.record_date.date()).days
            if days_since >= 7:
                should_remind = True
        
        if should_remind:
            next_week = today + timedelta(days=7)
            reminder_time = datetime.combine(next_week, datetime.min.time().replace(hour=9, minute=0))
            
            existing = Notification.query.filter(
                Notification.elderly_id == elderly.id,
                Notification.notification_type == 'examination',
                Notification.title == f'体检提醒: {elderly.name}',
                db.func.date(Notification.created_at) == today
            ).first()
            
            if not existing:
                notification = Notification(
                    elderly_id=elderly.id,
                    notification_type='examination',
                    title=f'体检提醒: {elderly.name}',
                    content=f'请为 {elderly.name} 安排常规健康检查。上次体检: {days_since}天前',
                    priority='normal',
                    scheduled_time=reminder_time,
                    sent_via='internal'
                )
                db.session.add(notification)
                
                staff = User.query.filter_by(role='staff').all()
                for user in staff:
                    existing_todo = TodoItem.query.filter(
                        TodoItem.user_id == user.id,
                        TodoItem.elderly_id == elderly.id,
                        TodoItem.title == f'安排体检: {elderly.name}',
                        db.func.date(TodoItem.created_at) == today
                    ).first()
                    
                    if not existing_todo:
                        todo = TodoItem(
                            user_id=user.id,
                            elderly_id=elderly.id,
                            title=f'安排体检: {elderly.name}',
                            description=f'该老人已有{days_since}天未进行健康检查，请安排体检',
                            priority='normal',
                            due_date=reminder_time
                        )
                        db.session.add(todo)
                
                created_count += 1
    
    db.session.commit()
    
    return {
        'created_count': created_count,
        'message': f'已创建 {created_count} 个体检提醒和待办事项'
    }

def check_duplicate_claims(elderly_id, claim_type, description, evidence_data):
    thirty_days_ago = datetime.utcnow() - timedelta(days=30)
    
    from app.models import HealthClaim
    
    similar_claims = HealthClaim.query.filter(
        HealthClaim.elderly_id == elderly_id,
        HealthClaim.claim_type == claim_type,
        HealthClaim.submitted_at >= thirty_days_ago,
        HealthClaim.status.in_(['pending', 'approved', 'duplicate'])
    ).all()
    
    duplicates = []
    for existing_claim in similar_claims:
        similarity_score = 0
        if existing_claim.description and description:
            common_words = set(description.lower().split()) & set(existing_claim.description.lower().split())
            total_words = set(description.lower().split()) | set(existing_claim.description.lower().split())
            if total_words:
                similarity_score = len(common_words) / len(total_words)
        
        if evidence_data and existing_claim.evidence_data:
            if evidence_data == existing_claim.evidence_data:
                similarity_score = max(similarity_score, 1.0)
        
        if similarity_score > 0.6:
            duplicates.append({
                'id': existing_claim.id,
                'title': existing_claim.title,
                'submitted_at': existing_claim.submitted_at.isoformat(),
                'similarity': round(similarity_score * 100, 2)
            })
    
    return duplicates

def get_allowed_equipment_types(elderly_id):
    latest_assessment = Assessment.query.filter_by(
        elderly_id=elderly_id,
        status='approved'
    ).order_by(Assessment.assessment_date.desc()).first()
    
    if not latest_assessment:
        return ['physiotherapy', 'walking_aid', 'exercise', 'other']
    
    care_level = latest_assessment.recommended_care_level
    
    allowed_types = ['other']
    
    if care_level in ['level1', 'level2', 'level3', 'level4']:
        allowed_types.append('exercise')
    
    if care_level in ['level2', 'level3', 'level4']:
        allowed_types.append('physiotherapy')
    
    if care_level in ['level3', 'level4']:
        allowed_types.append('walking_aid')
    
    return allowed_types

def can_elderly_use_equipment(elderly_id, equipment_type):
    allowed_types = get_allowed_equipment_types(elderly_id)
    return equipment_type in allowed_types

def get_elderly_priority(elderly_id):
    latest_assessment = Assessment.query.filter_by(
        elderly_id=elderly_id,
        status='approved'
    ).order_by(Assessment.assessment_date.desc()).first()
    
    if latest_assessment:
        care_level = latest_assessment.recommended_care_level
        if care_level in ['level4', '特护']:
            return 'critical'
        elif care_level in ['level3']:
            return 'high'
    
    return 'normal'
