from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from datetime import datetime, timedelta
from sqlalchemy import or_
from models import Member, Course, Booking, Coach, db

bookings = Blueprint('bookings', __name__)

@bookings.route('/')
@login_required
def list():
    if current_user.role not in ['admin', 'reception']:
        flash('您没有权限访问此页面', 'danger')
        return redirect(url_for('dashboard'))
    
    page = request.args.get('page', 1, type=int)
    per_page = 10
    
    pagination = Booking.query.order_by(Booking.create_time.desc()).paginate(page=page, per_page=per_page, error_out=False)
    weekday_names = {1: '周一', 2: '周二', 3: '周三', 4: '周四', 5: '周五', 6: '周六', 7: '周日'}
    
    return render_template('bookings/list.html', 
        pagination=pagination,
        weekday_names=weekday_names
    )

@bookings.route('/calendar')
@login_required
def calendar():
    today = datetime.now().date()
    week_dates = get_week_dates(today)
    
    courses = Course.query.all()
    
    bookings_by_date_member = {}
    for course in courses:
        for i, date in enumerate(week_dates):
            day_of_week = date.isoweekday()
            if course.weekday == day_of_week:
                date_str = date.strftime('%Y-%m-%d')
                if date_str not in bookings_by_date_member:
                    bookings_by_date_member[date_str] = {}
                
                existing_bookings = Booking.query.filter_by(
                    course_id=course.id,
                    book_date=date
                ).all()
                
                booked_members = set()
                for b in existing_bookings:
                    booked_members.add(b.member_id)
                
                bookings_by_date_member[date_str][course.id] = {
                    'course': course,
                    'booked_members': booked_members
                }
    
    weekday_names = ['一', '二', '三', '四', '五', '六', '日']
    date_strs = [d.strftime('%Y-%m-%d') for d in week_dates]
    
    return render_template('bookings/calendar.html',
        courses=courses,
        week_dates=week_dates,
        weekday_names=weekday_names,
        date_strs=date_strs,
        bookings_by_date_member=bookings_by_date_member,
        today=today
    )

@bookings.route('/book/<int:course_id>/<date_str>', methods=['POST'])
@login_required
def book(course_id, date_str):
    if current_user.role not in ['admin', 'reception']:
        flash('您没有权限执行此操作', 'danger')
        return redirect(url_for('bookings.calendar'))
    
    member_id = request.form.get('member_id', type=int)
    if not member_id:
        flash('请选择会员', 'danger')
        return redirect(url_for('bookings.calendar'))
    
    course = Course.query.get_or_404(course_id)
    member = Member.query.get_or_404(member_id)
    book_date = datetime.strptime(date_str, '%Y-%m-%d').date()
    
    existing = Booking.query.filter_by(
        member_id=member_id,
        course_id=course_id,
        book_date=book_date
    ).first()
    
    if existing:
        flash('该会员已预约此课程', 'warning')
        return redirect(url_for('bookings.calendar'))
    
    if course.booked >= course.capacity:
        flash('该课程已满员', 'danger')
        return redirect(url_for('bookings.calendar'))
    
    booking = Booking(
        member_id=member_id,
        course_id=course_id,
        book_date=book_date
    )
    db.session.add(booking)
    
    course.booked += 1
    db.session.commit()
    
    flash(f'{member.name} 预约成功', 'success')
    return redirect(url_for('bookings.calendar'))

@bookings.route('/cancel/<int:booking_id>', methods=['POST'])
@login_required
def cancel(booking_id):
    if current_user.role not in ['admin', 'reception']:
        flash('您没有权限执行此操作', 'danger')
        return redirect(url_for('bookings.list'))
    
    booking = Booking.query.get_or_404(booking_id)
    course = Course.query.get(booking.course_id)
    
    db.session.delete(booking)
    if course and course.booked > 0:
        course.booked -= 1
    db.session.commit()
    
    flash('预约已取消', 'info')
    return redirect(url_for('bookings.list'))

@bookings.route('/checkin', methods=['GET', 'POST'])
@login_required
def checkin():
    if current_user.role not in ['admin', 'reception']:
        flash('您没有权限访问此页面', 'danger')
        return redirect(url_for('dashboard'))
    
    today = datetime.now().date()
    bookings = []
    member = None
    phone = ''
    
    if request.method == 'POST':
        phone = request.form.get('phone', '').strip()
        member = Member.query.filter_by(phone=phone).first()
        
        if member:
            bookings = Booking.query.filter(
                Booking.member_id == member.id,
                Booking.book_date == today,
                Booking.checkin_time == None
            ).all()
        else:
            flash('未找到该会员', 'warning')
    
    return render_template('bookings/checkin.html',
        member=member,
        bookings=bookings,
        phone=phone
    )

@bookings.route('/do_checkin/<int:booking_id>', methods=['POST'])
@login_required
def do_checkin(booking_id):
    if current_user.role not in ['admin', 'reception']:
        flash('您没有权限执行此操作', 'danger')
        return redirect(url_for('dashboard'))
    
    booking = Booking.query.get_or_404(booking_id)
    booking.checkin_time = datetime.now()
    
    if booking.member.card_type == '次卡' and booking.member.remaining_count > 0:
        booking.member.remaining_count -= 1
    
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': f'{booking.member.name} 签到成功！'
    })

@bookings.route('/api/members')
@login_required
def api_members():
    search = request.args.get('q', '', type=str)
    
    query = Member.query.filter(Member.status == '正常')
    if search:
        search_pattern = f'%{search}%'
        query = query.filter(
            or_(
                Member.name.like(search_pattern),
                Member.phone.like(search_pattern)
            )
        )
    
    members = query.limit(10).all()
    
    return jsonify([{
        'id': m.id,
        'name': m.name,
        'phone': m.phone,
        'card_type': m.card_type
    } for m in members])

def get_week_dates(base_date):
    weekday = base_date.isoweekday()
    monday = base_date - timedelta(days=weekday - 1)
    dates = [monday + timedelta(days=i) for i in range(7)]
    return dates
