from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from app.models import HealthClaim, Elderly, User
from app import db
from app.services import check_duplicate_claims
from datetime import datetime, timedelta

claim = Blueprint('claim', __name__)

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
        force_submit = request.form.get('force_submit') == 'true'
        
        duplicates = check_duplicate_claims(
            elderly_id,
            claim_type,
            description,
            evidence_data
        )
        
        if duplicates:
            exact_duplicates = [d for d in duplicates if d['similarity'] >= 100]
            high_similarity = [d for d in duplicates if 60 <= d['similarity'] < 100]
            
            if exact_duplicates and not force_submit:
                duplicate_info = ', '.join([f"#{d['id']} - {d['title']} (100%相同)" for d in exact_duplicates])
                flash(f'检测到完全相同的健康成果记录: {duplicate_info}。请确认是否为重复提交，如确认不是重复，请勾选"确认不是重复提交"后重试。')
                return render_template('claim/create.html', 
                    elderly=elderly,
                    duplicates=duplicates,
                    exact_duplicates=exact_duplicates,
                    high_similarity=high_similarity,
                    submitted_data={
                        'claim_type': claim_type,
                        'title': title,
                        'description': description,
                        'evidence_data': evidence_data
                    }
                )
            
            if high_similarity and not force_submit:
                new_claim = HealthClaim(
                    elderly_id=elderly_id,
                    nurse_id=current_user.id,
                    claim_type=claim_type,
                    title=title,
                    description=description,
                    evidence_data=evidence_data
                )
                new_claim.status = 'duplicate'
                new_claim.duplicate_check_result = str(duplicates)
                
                db.session.add(new_claim)
                db.session.commit()
                
                similar_info = ', '.join([f"#{d['id']} - {d['title']} ({d['similarity']}%相似)" for d in high_similarity])
                flash(f'检测到相似的健康成果记录: {similar_info}。记录已保存，需要确认提交后才能进入审核流程。')
                return redirect(url_for('claim.detail', claim_id=new_claim.id))
        
        new_claim = HealthClaim(
            elderly_id=elderly_id,
            nurse_id=current_user.id,
            claim_type=claim_type,
            title=title,
            description=description,
            evidence_data=evidence_data
        )
        
        new_claim.status = 'pending'
        new_claim.duplicate_check_result = '未检测到重复记录' if not duplicates else '已确认提交（原检测到相似记录）'
        
        db.session.add(new_claim)
        db.session.commit()
        
        flash('健康成果已提交，等待医生审核')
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
