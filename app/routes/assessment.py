from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from app.models import Assessment, Elderly, User
from app import db
from app.services import update_care_plan_after_assessment
from datetime import datetime, date

assessment = Blueprint('assessment', __name__)

@assessment.route('/')
@login_required
def list():
    status_filter = request.args.get('status', '')
    elderly_filter = request.args.get('elderly_id', type=int)
    page = request.args.get('page', 1, type=int)
    
    query = Assessment.query
    
    if status_filter:
        query = query.filter_by(status=status_filter)
    if elderly_filter:
        query = query.filter_by(elderly_id=elderly_filter)
    
    pagination = query.order_by(Assessment.created_at.desc()).paginate(
        page=page, per_page=20, error_out=False
    )
    
    return render_template('assessment/list.html',
        assessments=pagination.items,
        pagination=pagination,
        status_filter=status_filter,
        elderly_filter=elderly_filter
    )

@assessment.route('/<int:assessment_id>')
@login_required
def detail(assessment_id):
    assessment_info = Assessment.query.get_or_404(assessment_id)
    elderly_info = Elderly.query.get(assessment_info.elderly_id)
    assessor = User.query.get(assessment_info.assessor_id) if assessment_info.assessor_id else None
    approver = User.query.get(assessment_info.approved_by) if assessment_info.approved_by else None
    
    return render_template('assessment/detail.html',
        assessment=assessment_info,
        elderly=elderly_info,
        assessor=assessor,
        approver=approver
    )

@assessment.route('/create/<int:elderly_id>', methods=['GET', 'POST'])
@login_required
def create(elderly_id):
    elderly_info = Elderly.query.get_or_404(elderly_id)
    
    if request.method == 'POST':
        new_assessment = Assessment(
            elderly_id=elderly_id,
            assessor_id=current_user.id,
            assessment_date=datetime.strptime(request.form.get('assessment_date'), '%Y-%m-%d').date() if request.form.get('assessment_date') else date.today(),
            assessment_type=request.form.get('assessment_type', 'regular'),
            physical_ability=request.form.get('physical_ability'),
            cognitive_level=request.form.get('cognitive_level'),
            daily_activity=request.form.get('daily_activity'),
            medical_history=request.form.get('medical_history'),
            allergic_history=request.form.get('allergic_history'),
            nutritional_status=request.form.get('nutritional_status'),
            psychological_status=request.form.get('psychological_status'),
            recommended_care_level=request.form.get('recommended_care_level'),
            notes=request.form.get('notes'),
            status='pending'
        )
        
        db.session.add(new_assessment)
        db.session.commit()
        
        flash('评估记录创建成功，等待审核')
        return redirect(url_for('assessment.detail', assessment_id=new_assessment.id))
    
    return render_template('assessment/create.html', elderly=elderly_info)

@assessment.route('/<int:assessment_id>/edit', methods=['GET', 'POST'])
@login_required
def edit(assessment_id):
    assessment_info = Assessment.query.get_or_404(assessment_id)
    
    if assessment_info.status != 'pending':
        flash('只有待审核状态的评估可以编辑')
        return redirect(url_for('assessment.detail', assessment_id=assessment_id))
    
    if request.method == 'POST':
        assessment_info.assessment_date = datetime.strptime(request.form.get('assessment_date'), '%Y-%m-%d').date() if request.form.get('assessment_date') else assessment_info.assessment_date
        assessment_info.assessment_type = request.form.get('assessment_type')
        assessment_info.physical_ability = request.form.get('physical_ability')
        assessment_info.cognitive_level = request.form.get('cognitive_level')
        assessment_info.daily_activity = request.form.get('daily_activity')
        assessment_info.medical_history = request.form.get('medical_history')
        assessment_info.allergic_history = request.form.get('allergic_history')
        assessment_info.nutritional_status = request.form.get('nutritional_status')
        assessment_info.psychological_status = request.form.get('psychological_status')
        assessment_info.recommended_care_level = request.form.get('recommended_care_level')
        assessment_info.notes = request.form.get('notes')
        
        db.session.commit()
        flash('评估记录更新成功')
        return redirect(url_for('assessment.detail', assessment_id=assessment_id))
    
    return render_template('assessment/edit.html', assessment=assessment_info)

@assessment.route('/<int:assessment_id>/approve', methods=['POST'])
@login_required
def approve(assessment_id):
    if current_user.role not in ['admin', 'doctor']:
        flash('您没有审核权限')
        return redirect(url_for('assessment.list'))
    
    assessment_info = Assessment.query.get_or_404(assessment_id)
    
    if assessment_info.status != 'pending':
        flash('该评估已审核或被拒绝')
        return redirect(url_for('assessment.detail', assessment_id=assessment_id))
    
    assessment_info.status = 'approved'
    assessment_info.approved_by = current_user.id
    assessment_info.approved_at = datetime.utcnow()
    
    db.session.commit()
    
    success, message = update_care_plan_after_assessment(assessment_id)
    
    if success:
        flash(f'评估已审核通过。{message}')
    else:
        flash(f'评估已审核通过，但护理计划更新失败: {message}')
    
    return redirect(url_for('assessment.detail', assessment_id=assessment_id))

@assessment.route('/<int:assessment_id>/reject', methods=['POST'])
@login_required
def reject(assessment_id):
    if current_user.role not in ['admin', 'doctor']:
        flash('您没有审核权限')
        return redirect(url_for('assessment.list'))
    
    assessment_info = Assessment.query.get_or_404(assessment_id)
    
    if assessment_info.status != 'pending':
        flash('该评估已审核或被拒绝')
        return redirect(url_for('assessment.detail', assessment_id=assessment_id))
    
    assessment_info.status = 'rejected'
    assessment_info.approved_by = current_user.id
    assessment_info.approved_at = datetime.utcnow()
    assessment_info.notes = request.form.get('notes', '') + '\n[拒绝原因]: ' + request.form.get('reject_reason', '')
    
    db.session.commit()
    flash('评估已拒绝')
    
    return redirect(url_for('assessment.detail', assessment_id=assessment_id))
