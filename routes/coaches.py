from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from datetime import datetime
from models import Coach, Course, db

coaches = Blueprint('coaches', __name__)

@coaches.route('/')
@login_required
def list():
    if current_user.role not in ['admin']:
        flash('您没有权限访问此页面', 'danger')
        return redirect(url_for('dashboard'))
    
    page = request.args.get('page', 1, type=int)
    per_page = 10
    
    pagination = Coach.query.order_by(Coach.id.desc()).paginate(page=page, per_page=per_page, error_out=False)
    
    return render_template('coaches/list.html', pagination=pagination)

@coaches.route('/add', methods=['GET', 'POST'])
@login_required
def add():
    if current_user.role not in ['admin']:
        flash('您没有权限访问此页面', 'danger')
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        name = request.form.get('name')
        phone = request.form.get('phone')
        specialty = request.form.get('specialty')
        status = request.form.get('status')
        
        if not name or not phone:
            flash('姓名和手机号不能为空', 'danger')
            return redirect(url_for('coaches.add'))
        
        coach = Coach(
            name=name,
            phone=phone,
            specialty=specialty,
            status=status
        )
        db.session.add(coach)
        db.session.commit()
        
        flash('教练添加成功', 'success')
        return redirect(url_for('coaches.list'))
    
    return render_template('coaches/form.html', coach=None)

@coaches.route('/edit/<int:id>', methods=['GET', 'POST'])
@login_required
def edit(id):
    if current_user.role not in ['admin']:
        flash('您没有权限访问此页面', 'danger')
        return redirect(url_for('dashboard'))
    
    coach = Coach.query.get_or_404(id)
    
    if request.method == 'POST':
        coach.name = request.form.get('name')
        coach.phone = request.form.get('phone')
        coach.specialty = request.form.get('specialty')
        coach.status = request.form.get('status')
        
        db.session.commit()
        flash('教练信息更新成功', 'success')
        return redirect(url_for('coaches.list'))
    
    return render_template('coaches/form.html', coach=coach)

@coaches.route('/delete/<int:id>', methods=['POST'])
@login_required
def delete(id):
    if not current_user.is_admin():
        flash('只有管理员可以删除教练', 'danger')
        return redirect(url_for('coaches.list'))
    
    coach = Coach.query.get_or_404(id)
    
    has_courses = Course.query.filter_by(coach_id=id).first()
    if has_courses:
        flash('该教练有关联课程，无法删除', 'danger')
        return redirect(url_for('coaches.list'))
    
    db.session.delete(coach)
    db.session.commit()
    flash('教练删除成功', 'success')
    return redirect(url_for('coaches.list'))
