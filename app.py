from flask import Flask, render_template, redirect, url_for, session, flash, request, jsonify
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from datetime import datetime, timedelta
from sqlalchemy import or_
import os

from models import db

login_manager = LoginManager()

def create_app():
    app = Flask(__name__)
    app.config['SECRET_KEY'] = 'gym-secret-key-2024'
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///gym.db'
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    
    db.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = 'auth.login'
    login_manager.login_message = '请先登录系统'
    
    from models import User, Member, Coach, Course, Booking, Payment
    
    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))
    
    from routes.auth import auth as auth_blueprint
    app.register_blueprint(auth_blueprint)
    
    from routes.members import members as members_blueprint
    app.register_blueprint(members_blueprint, url_prefix='/members')
    
    from routes.courses import courses as courses_blueprint
    app.register_blueprint(courses_blueprint, url_prefix='/courses')
    
    from routes.bookings import bookings as bookings_blueprint
    app.register_blueprint(bookings_blueprint, url_prefix='/bookings')
    
    from routes.finance import finance as finance_blueprint
    app.register_blueprint(finance_blueprint, url_prefix='/finance')
    
    from routes.coaches import coaches as coaches_blueprint
    app.register_blueprint(coaches_blueprint, url_prefix='/coaches')
    
    @app.route('/')
    @login_required
    def index():
        return redirect(url_for('dashboard'))
    
    @app.route('/dashboard')
    @login_required
    def dashboard():
        today = datetime.now().date()
        
        today_checkins = Booking.query.filter(
            Booking.checkin_time >= datetime.combine(today, datetime.min.time()),
            Booking.checkin_time != None
        ).count()
        
        month_start = today.replace(day=1)
        month_new_members = Member.query.filter(
            Member.create_time >= datetime.combine(month_start, datetime.min.time())
        ).count()
        
        month_revenue = db.session.query(db.func.sum(Payment.amount)).filter(
            Payment.pay_time >= datetime.combine(month_start, datetime.min.time())
        ).scalar() or 0
        
        soon_expire = Member.query.filter(
            Member.status == '正常',
            Member.expire_date <= today + timedelta(days=7),
            Member.expire_date >= today
        ).count()
        
        last_7_days = []
        last_7_dates = []
        for i in range(6, -1, -1):
            date = today - timedelta(days=i)
            last_7_dates.append(date.strftime('%m-%d'))
            day_revenue = db.session.query(db.func.sum(Payment.amount)).filter(
                db.func.date(Payment.pay_time) == date
            ).scalar() or 0
            last_7_days.append(float(day_revenue))
        
        course_bookings = db.session.query(
            Course.course_name,
            db.func.count(Booking.id).label('count')
        ).join(Booking, Course.id == Booking.course_id).filter(
            db.func.date(Course.weekday) == today.isoweekday()
        ).group_by(Course.id, Course.course_name).all()
        
        pie_labels = []
        pie_data = []
        for cb in course_bookings:
            pie_labels.append(cb.course_name)
            pie_data.append(cb.count)
        
        if not pie_labels:
            pie_labels = ['暂无数据']
            pie_data = [1]
        
        return render_template('dashboard.html',
            today_checkins=today_checkins,
            month_new_members=month_new_members,
            month_revenue=month_revenue,
            soon_expire=soon_expire,
            last_7_dates=last_7_dates,
            last_7_days=last_7_days,
            pie_labels=pie_labels,
            pie_data=pie_data
        )
    
    @app.route('/api/members')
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
            'card_type': m.card_type,
            'remaining_count': m.remaining_count
        } for m in members])
    
    with app.app_context():
        db.create_all()
        init_test_data()
    
    return app

def init_test_data():
    from models import User, Member, Coach, Course, Payment
    from werkzeug.security import generate_password_hash
    from datetime import datetime, timedelta
    
    if not User.query.filter_by(username='admin').first():
        admin = User(
            username='admin',
            password_hash=generate_password_hash('admin123'),
            role='admin',
            name='系统管理员'
        )
        db.session.add(admin)
    
    if not User.query.filter_by(username='reception').first():
        reception = User(
            username='reception',
            password_hash=generate_password_hash('123456'),
            role='reception',
            name='前台小张'
        )
        db.session.add(reception)
    
    if not User.query.filter_by(username='coach1').first():
        coach_user = User(
            username='coach1',
            password_hash=generate_password_hash('123456'),
            role='coach',
            name='李教练'
        )
        db.session.add(coach_user)
    
    if not Coach.query.first():
        coach = Coach(
            name='李教练',
            phone='13800138001',
            specialty='有氧操,瑜伽,普拉提',
            status='在职'
        )
        db.session.add(coach)
        
        coach2 = Coach(
            name='王教练',
            phone='13800138002',
            specialty='力量训练,HIIT,拳击',
            status='在职'
        )
        db.session.add(coach2)
    
    if not Member.query.first():
        member1 = Member(
            name='张三',
            phone='13900139001',
            card_type='年卡',
            start_date=datetime.now().date(),
            expire_date=(datetime.now() + timedelta(days=365)).date(),
            remaining_count=0,
            status='正常'
        )
        db.session.add(member1)
        
        member2 = Member(
            name='李四',
            phone='13900139002',
            card_type='月卡',
            start_date=datetime.now().date(),
            expire_date=(datetime.now() + timedelta(days=30)).date(),
            remaining_count=0,
            status='正常'
        )
        db.session.add(member2)
        
        member3 = Member(
            name='王五',
            phone='13900139003',
            card_type='次卡',
            start_date=datetime.now().date(),
            expire_date=(datetime.now() + timedelta(days=90)).date(),
            remaining_count=20,
            status='正常'
        )
        db.session.add(member3)
        
        member4 = Member(
            name='赵六',
            phone='13900139004',
            card_type='季卡',
            start_date=(datetime.now() - timedelta(days=80)).date(),
            expire_date=(datetime.now() + timedelta(days=10)).date(),
            remaining_count=0,
            status='正常'
        )
        db.session.add(member4)
    
    if not Course.query.first():
        course1 = Course(
            course_name='有氧操',
            coach_id=1,
            weekday=1,
            start_time='09:00',
            end_time='10:00',
            classroom='操房A',
            capacity=20,
            booked=5
        )
        db.session.add(course1)
        
        course2 = Course(
            course_name='瑜伽',
            coach_id=1,
            weekday=2,
            start_time='10:00',
            end_time='11:00',
            classroom='瑜伽室',
            capacity=15,
            booked=10
        )
        db.session.add(course2)
        
        course3 = Course(
            course_name='HIIT训练',
            coach_id=2,
            weekday=3,
            start_time='14:00',
            end_time='15:00',
            classroom='力量区',
            capacity=12,
            booked=8
        )
        db.session.add(course3)
        
        course4 = Course(
            course_name='普拉提',
            coach_id=1,
            weekday=4,
            start_time='09:00',
            end_time='10:00',
            classroom='操房A',
            capacity=18,
            booked=15
        )
        db.session.add(course4)
        
        course5 = Course(
            course_name='拳击',
            coach_id=2,
            weekday=5,
            start_time='16:00',
            end_time='17:00',
            classroom='拳击馆',
            capacity=10,
            booked=10
        )
        db.session.add(course5)
    
    if not Payment.query.first():
        payment1 = Payment(
            member_id=1,
            member_name='张三',
            item='办卡-年卡',
            amount=2999,
            pay_time=datetime.now(),
            operator='系统'
        )
        db.session.add(payment1)
        
        payment2 = Payment(
            member_id=2,
            member_name='李四',
            item='办卡-月卡',
            amount=399,
            pay_time=datetime.now() - timedelta(days=5),
            operator='系统'
        )
        db.session.add(payment2)
    
    db.session.commit()

if __name__ == '__main__':
    app = create_app()
    app.run(debug=True, port=5000)
