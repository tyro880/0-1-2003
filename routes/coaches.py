from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from datetime import datetime, timedelta
from models import Coach, Course, Member, Booking, db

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

def get_current_coach():
    return Coach.query.filter_by(name=current_user.name).first()

@coaches.route('/coach_members')
@login_required
def coach_members():
    if current_user.role not in ['coach']:
        flash('您没有权限访问此页面', 'danger')
        return redirect(url_for('dashboard'))
    
    coach = get_current_coach()
    if not coach:
        flash('未找到教练信息', 'danger')
        return redirect(url_for('dashboard'))
    
    page = request.args.get('page', 1, type=int)
    per_page = 10
    search = request.args.get('search', '', type=str)
    
    today = datetime.now().date()
    coach_bookings = Booking.query.filter(
        Course.coach_id == coach.id,
        Booking.course_id == Course.id
    ).all()
    
    member_ids = set()
    for b in coach_bookings:
        member_ids.add(b.member_id)
    
    query = Member.query.filter(Member.id.in_(member_ids))
    
    if search:
        query = query.filter(
            Member.name.contains(search) | 
            Member.phone.contains(search)
        )
    
    pagination = query.order_by(Member.name).paginate(page=page, per_page=per_page, error_out=False)
    
    return render_template('coaches/coach_members.html', 
        pagination=pagination,
        today=today,
        search=search
    )

@coaches.route('/coach_bookings')
@login_required
def coach_bookings():
    if current_user.role not in ['coach']:
        flash('您没有权限访问此页面', 'danger')
        return redirect(url_for('dashboard'))
    
    coach = get_current_coach()
    if not coach:
        flash('未找到教练信息', 'danger')
        return redirect(url_for('dashboard'))
    
    today = datetime.now().date()
    tomorrow = today + timedelta(days=1)
    
    today_bookings = Booking.query.filter(
        Course.coach_id == coach.id,
        Booking.course_id == Course.id,
        Booking.book_date == today
    ).order_by(Course.start_time).all()
    
    tomorrow_bookings = Booking.query.filter(
        Course.coach_id == coach.id,
        Booking.course_id == Course.id,
        Booking.book_date == tomorrow
    ).order_by(Course.start_time).all()
    
    return render_template('coaches/coach_bookings.html',
        today=today,
        tomorrow=tomorrow,
        today_bookings=today_bookings,
        tomorrow_bookings=tomorrow_bookings
    )

@coaches.route('/coach_bookings/checkin/<int:booking_id>', methods=['POST'])
@login_required
def coach_checkin(booking_id):
    if current_user.role not in ['coach']:
        return jsonify({'success': False, 'message': '权限不足'})
    
    booking = Booking.query.get_or_404(booking_id)
    coach = get_current_coach()
    
    if booking.course.coach_id != coach.id:
        return jsonify({'success': False, 'message': '这不是您的课程'})
    
    if booking.checkin_time:
        return jsonify({'success': False, 'message': '已签到'})
    
    booking.checkin_time = datetime.now()
    
    if booking.member.card_type == '次卡' and booking.member.remaining_count > 0:
        booking.member.remaining_count -= 1
    
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': f'{booking.member.name} 签到成功！'
    })

@coaches.route('/coach_bookings/cancel/<int:booking_id>', methods=['POST'])
@login_required
def coach_cancel_booking(booking_id):
    if current_user.role not in ['coach']:
        flash('您没有权限执行此操作', 'danger')
        return redirect(url_for('dashboard'))
    
    booking = Booking.query.get_or_404(booking_id)
    coach = get_current_coach()
    
    if booking.course.coach_id != coach.id:
        flash('这不是您的课程', 'danger')
        return redirect(url_for('coaches.coach_bookings'))
    
    course = booking.course
    db.session.delete(booking)
    
    if course and course.booked > 0:
        course.booked -= 1
    
    db.session.commit()
    flash('预约已取消', 'info')
    return redirect(url_for('coaches.coach_bookings'))

@coaches.route('/coach_courses')
@login_required
def coach_courses():
    if current_user.role not in ['coach']:
        flash('您没有权限访问此页面', 'danger')
        return redirect(url_for('dashboard'))
    
    coach = get_current_coach()
    if not coach:
        flash('未找到教练信息', 'danger')
        return redirect(url_for('dashboard'))
    
    weekday_names = {1: '周一', 2: '周二', 3: '周三', 4: '周四', 5: '周五', 6: '周六', 7: '周日'}
    
    courses = Course.query.filter_by(coach_id=coach.id).order_by(Course.weekday, Course.start_time).all()
    
    return render_template('coaches/coach_courses.html',
        courses=courses,
        coach=coach,
        weekday_names=weekday_names
    )
