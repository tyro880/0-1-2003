from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from datetime import datetime
from models import Coach, Course, db

courses = Blueprint('courses', __name__)

@courses.route('/')
@login_required
def list():
    if current_user.role not in ['admin']:
        flash('您没有权限访问此页面', 'danger')
        return redirect(url_for('dashboard'))
    
    page = request.args.get('page', 1, type=int)
    per_page = 10
    
    pagination = Course.query.order_by(Course.weekday, Course.start_time).paginate(page=page, per_page=per_page, error_out=False)
    coaches = Coach.query.filter_by(status='在职').all()
    
    weekday_names = {1: '周一', 2: '周二', 3: '周三', 4: '周四', 5: '周五', 6: '周六', 7: '周日'}
    
    return render_template('courses/list.html', 
        pagination=pagination,
        coaches=coaches,
        weekday_names=weekday_names
    )

@courses.route('/add', methods=['GET', 'POST'])
@login_required
def add():
    if current_user.role not in ['admin']:
        flash('您没有权限访问此页面', 'danger')
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        course_name = request.form.get('course_name')
        coach_id = request.form.get('coach_id', type=int)
        weekday = request.form.get('weekday', type=int)
        start_time = request.form.get('start_time')
        end_time = request.form.get('end_time')
        classroom = request.form.get('classroom')
        capacity = request.form.get('capacity', type=int)
        
        conflict = check_conflict(coach_id, classroom, weekday, start_time, end_time)
        if conflict:
            flash(conflict, 'danger')
            return redirect(url_for('courses.add'))
        
        course = Course(
            course_name=course_name,
            coach_id=coach_id,
            weekday=weekday,
            start_time=start_time,
            end_time=end_time,
            classroom=classroom,
            capacity=capacity,
            booked=0
        )
        db.session.add(course)
        db.session.commit()
        
        flash('课程添加成功', 'success')
        return redirect(url_for('courses.list'))
    
    coaches = Coach.query.filter_by(status='在职').all()
    return render_template('courses/form.html', course=None, coaches=coaches)

@courses.route('/edit/<int:id>', methods=['GET', 'POST'])
@login_required
def edit(id):
    if current_user.role not in ['admin']:
        flash('您没有权限访问此页面', 'danger')
        return redirect(url_for('dashboard'))
    
    course = Course.query.get_or_404(id)
    
    if request.method == 'POST':
        course_name = request.form.get('course_name')
        coach_id = request.form.get('coach_id', type=int)
        weekday = request.form.get('weekday', type=int)
        start_time = request.form.get('start_time')
        end_time = request.form.get('end_time')
        classroom = request.form.get('classroom')
        capacity = request.form.get('capacity', type=int)
        
        if capacity < course.booked:
            flash('容量不能小于已预约人数', 'danger')
            return redirect(url_for('courses.edit', id=id))
        
        conflict = check_conflict(coach_id, classroom, weekday, start_time, end_time, exclude_id=id)
        if conflict:
            flash(conflict, 'danger')
            return redirect(url_for('courses.edit', id=id))
        
        course.course_name = course_name
        course.coach_id = coach_id
        course.weekday = weekday
        course.start_time = start_time
        course.end_time = end_time
        course.classroom = classroom
        course.capacity = capacity
        
        db.session.commit()
        flash('课程更新成功', 'success')
        return redirect(url_for('courses.list'))
    
    coaches = Coach.query.filter_by(status='在职').all()
    return render_template('courses/form.html', course=course, coaches=coaches)

@courses.route('/delete/<int:id>', methods=['POST'])
@login_required
def delete(id):
    if not current_user.is_admin():
        flash('只有管理员可以删除课程', 'danger')
        return redirect(url_for('courses.list'))
    
    course = Course.query.get_or_404(id)
    if course.booked > 0:
        flash('该课程已有学员预约，无法删除', 'danger')
        return redirect(url_for('courses.list'))
    
    db.session.delete(course)
    db.session.commit()
    flash('课程删除成功', 'success')
    return redirect(url_for('courses.list'))

@courses.route('/api/coaches')
@login_required
def api_coaches():
    coaches = Coach.query.filter_by(status='在职').all()
    return jsonify([{
        'id': c.id,
        'name': c.name,
        'specialty': c.specialty
    } for c in coaches])

def check_conflict(coach_id, classroom, weekday, start_time, end_time, exclude_id=None):
    query = Course.query.filter(
        Course.weekday == weekday,
        ((Course.start_time < end_time) & (Course.end_time > start_time))
    )
    
    if exclude_id:
        query = query.filter(Course.id != exclude_id)
    
    coach_conflict = query.filter(Course.coach_id == coach_id).first()
    if coach_conflict:
        return f'时间冲突：教练在{coach_conflict.start_time}-{coach_conflict.end_time}已有课程：{coach_conflict.course_name}'
    
    classroom_conflict = query.filter(Course.classroom == classroom).first()
    if classroom_conflict:
        return f'时间冲突：教室{classroom}在{conflict.start_time}-{conflict.end_time}已有课程：{conflict.course_name}'
    
    return None
