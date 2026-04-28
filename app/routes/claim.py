from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from app.models import HealthClaim, Elderly, User
from app import db
from datetime import datetime, timedelta

claim = Blueprint('claim', __name__)

def check_for_duplicates(elderly_id, claim_type, description, evidence_data):
    thirty_days_ago = datetime.utcnow() - timedelta(days=30)
    
    similar_claims = HealthClaim.query.filter(
        HealthClaim.elderly_id == elderly_id,
        HealthClaim.claim_type == claim_type,
        HealthClaim.submitted_at >= thirty_days_ago,
        HealthClaim.status.in_(['pending', 'approved'])
    ).all()
    
    duplicates = []
    for existing_claim in similar_claims:
        similarity_score = 0
        if existing_claim.description:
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

@claim.route('/')
@login_required
def list():
    status_filter = request.args.get('status', '')
    elderly_filter = request.args.get('elderly_id', type=int)
    page = request.args.get('page', 1, type=int)
    
    query = HealthClaim.query
    
    if status_filter:
        query = query.filter_by(status=status_filter)
    if elderly_filter:
        query = query.filter_by(elderly_id=elderly_filter)
    
    if current_user.role == 'nurse':
        query = query.filter_by(nurse_id=current_user.id)
    
    pagination = query.order_by(HealthClaim.created_at.desc()).paginate(
        page=page, per_page=20, error_out=False
    )
    
    return render_template('claim/list.html',
        claims=pagination.items,
        pagination=pagination,
        status_filter=status_filter,
        elderly_filter=elderly_filter
    )

@claim.route('/<int:claim_id>')
@login_required
def detail(claim_id):
    claim_info = HealthClaim.query.get_or_404(claim_id)
    elderly = Elderly.query.get(claim_info.elderly_id)
    nurse = User.query.get(claim_info.nurse_id) if claim_info.nurse_id else None
    doctor = User.query.get(claim_info.doctor_id) if claim_info.doctor_id else None
    
    return render_template('claim/detail.html',
        claim=claim_info,
        elderly=elderly,
        nurse=nurse,
        doctor=doctor
    )

@claim.route('/create/<int:elderly_id>', methods=['GET', 'POST'])
@login_required
def create(elderly_id):
    if current_user.role not in ['nurse', 'admin']:
        flash('只有护工或管理员可以提交健康成果')
        return redirect(url_for('claim.list'))
    
    elderly = Elderly.query.get_or_404(elderly_id)
    
    if request.method == 'POST':
        claim_type = request.form.get('claim_type')
        title = request.form.get('title')
        description = request.form.get('description', '')
        evidence_data = request.form.get('evidence_data', '')
        
        duplicates = check_for_duplicates(
            elderly_id,
            claim_type,
            description,
            evidence_data
        )
        
        new_claim = HealthClaim(
            elderly_id=elderly_id,
            nurse_id=current_user.id,
            claim_type=claim_type,
            title=title,
            description=description,
            evidence_data=evidence_data
        )
        
        if duplicates:
            new_claim.status = 'duplicate'
            new_claim.duplicate_check_result = str(duplicates)
            flash('检测到相似的健康成果记录，请确认是否为重复提交')
        else:
            new_claim.status = 'pending'
            new_claim.duplicate_check_result = '未检测到重复记录'
            flash('健康成果已提交，等待医生审核')
        
        db.session.add(new_claim)
        db.session.commit()
        
        return redirect(url_for('claim.detail', claim_id=new_claim.id))
    
    return render_template('claim/create.html', elderly=elderly)

@claim.route('/<int:claim_id>/confirm-submit', methods=['POST'])
@login_required
def confirm_submit(claim_id):
    if current_user.role not in ['nurse', 'admin']:
        flash('只有护工或管理员可以操作')
        return redirect(url_for('claim.list'))
    
    claim_info = HealthClaim.query.get_or_404(claim_id)
    
    if claim_info.nurse_id != current_user.id and current_user.role != 'admin':
        flash('您只能操作自己提交的记录')
        return redirect(url_for('claim.list'))
    
    if claim_info.status != 'duplicate':
        flash('该记录无需确认')
        return redirect(url_for('claim.detail', claim_id=claim_id))
    
    claim_info.status = 'pending'
    db.session.commit()
    
    flash('已确认提交，等待医生审核')
    return redirect(url_for('claim.detail', claim_id=claim_id))

@claim.route('/<int:claim_id>/review', methods=['GET', 'POST'])
@login_required
def review(claim_id):
    if current_user.role not in ['doctor', 'admin']:
        flash('只有医生或管理员可以审核')
        return redirect(url_for('claim.list'))
    
    claim_info = HealthClaim.query.get_or_404(claim_id)
    
    if claim_info.status not in ['pending', 'duplicate']:
        flash('该记录已审核或被拒绝')
        return redirect(url_for('claim.detail', claim_id=claim_id))
    
    if request.method == 'POST':
        action = request.form.get('action')
        comments = request.form.get('review_comments', '')
        
        claim_info.doctor_id = current_user.id
        claim_info.review_comments = comments
        claim_info.reviewed_at = datetime.utcnow()
        
        if action == 'approve':
            claim_info.status = 'approved'
            flash('健康成果已审核通过并入库')
        elif action == 'reject':
            claim_info.status = 'rejected'
            flash('健康成果已拒绝')
        
        db.session.commit()
        return redirect(url_for('claim.detail', claim_id=claim_id))
    
    elderly = Elderly.query.get(claim_info.elderly_id)
    nurse = User.query.get(claim_info.nurse_id) if claim_info.nurse_id else None
    
    return render_template('claim/review.html',
        claim=claim_info,
        elderly=elderly,
        nurse=nurse
    )

@claim.route('/<int:claim_id>/withdraw', methods=['POST'])
@login_required
def withdraw(claim_id):
    claim_info = HealthClaim.query.get_or_404(claim_id)
    
    if claim_info.nurse_id != current_user.id and current_user.role != 'admin':
        flash('您只能撤回自己提交的记录')
        return redirect(url_for('claim.list'))
    
    if claim_info.status not in ['pending', 'duplicate']:
        flash('该记录已审核，无法撤回')
        return redirect(url_for('claim.detail', claim_id=claim_id))
    
    claim_info.status = 'withdrawn'
    db.session.commit()
    
    flash('健康成果已撤回')
    return redirect(url_for('claim.list'))

@claim.route('/api/check-duplicates', methods=['POST'])
@login_required
def api_check_duplicates():
    elderly_id = request.json.get('elderly_id')
    claim_type = request.json.get('claim_type')
    description = request.json.get('description', '')
    evidence_data = request.json.get('evidence_data', '')
    
    if not all([elderly_id, claim_type]):
        return jsonify({'error': '缺少必要参数'}), 400
    
    duplicates = check_for_duplicates(elderly_id, claim_type, description, evidence_data)
    
    return jsonify({
        'has_duplicates': len(duplicates) > 0,
        'duplicates': duplicates
    })
