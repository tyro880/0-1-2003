from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from datetime import datetime

db = SQLAlchemy()

class User(UserMixin, db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    name = db.Column(db.String(80), nullable=False)
    role = db.Column(db.String(20), nullable=False)
    create_time = db.Column(db.DateTime, default=datetime.now)
    
    def is_admin(self):
        return self.role == 'admin'
    
    def is_reception(self):
        return self.role == 'reception'
    
    def is_coach(self):
        return self.role == 'coach'

class Member(db.Model):
    __tablename__ = 'members'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False)
    phone = db.Column(db.String(20), unique=True, nullable=False)
    card_type = db.Column(db.String(20), nullable=False)
    start_date = db.Column(db.Date, nullable=False)
    expire_date = db.Column(db.Date, nullable=False)
    remaining_count = db.Column(db.Integer, default=0)
    status = db.Column(db.String(20), default='正常')
    create_time = db.Column(db.DateTime, default=datetime.now)
    
    bookings = db.relationship('Booking', backref='member', lazy=True)

class Coach(db.Model):
    __tablename__ = 'coaches'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False)
    phone = db.Column(db.String(20), nullable=False)
    specialty = db.Column(db.String(200), nullable=True)
    status = db.Column(db.String(20), default='在职')
    create_time = db.Column(db.DateTime, default=datetime.now)
    
    courses = db.relationship('Course', backref='coach', lazy=True)

class Course(db.Model):
    __tablename__ = 'courses'
    
    id = db.Column(db.Integer, primary_key=True)
    course_name = db.Column(db.String(100), nullable=False)
    coach_id = db.Column(db.Integer, db.ForeignKey('coaches.id'), nullable=False)
    weekday = db.Column(db.Integer, nullable=False)
    start_time = db.Column(db.String(10), nullable=False)
    end_time = db.Column(db.String(10), nullable=False)
    classroom = db.Column(db.String(50), nullable=False)
    capacity = db.Column(db.Integer, nullable=False)
    booked = db.Column(db.Integer, default=0)
    create_time = db.Column(db.DateTime, default=datetime.now)
    
    bookings = db.relationship('Booking', backref='course', lazy=True)

class Booking(db.Model):
    __tablename__ = 'bookings'
    
    id = db.Column(db.Integer, primary_key=True)
    member_id = db.Column(db.Integer, db.ForeignKey('members.id'), nullable=False)
    course_id = db.Column(db.Integer, db.ForeignKey('courses.id'), nullable=False)
    book_date = db.Column(db.Date, nullable=False)
    checkin_time = db.Column(db.DateTime, nullable=True)
    create_time = db.Column(db.DateTime, default=datetime.now)
    
    __table_args__ = (
        db.UniqueConstraint('member_id', 'course_id', 'book_date', name='_member_course_date_uc'),
    )

class Payment(db.Model):
    __tablename__ = 'payments'
    
    id = db.Column(db.Integer, primary_key=True)
    member_id = db.Column(db.Integer, db.ForeignKey('members.id'), nullable=True)
    member_name = db.Column(db.String(80), nullable=False)
    item = db.Column(db.String(100), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    pay_time = db.Column(db.DateTime, default=datetime.now)
    operator = db.Column(db.String(80), nullable=False)
    create_time = db.Column(db.DateTime, default=datetime.now)
