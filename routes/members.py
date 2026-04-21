from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from datetime import datetime, timedelta
from models import Member, Payment, db

members = Blueprint('members', __name__)

@members.route('/')
@login_required
def list():
    if current_user.role not in ['admin', 'reception']:
        flash('您没有权限访问此页面', 'danger')
        return redirect(url_for('dashboard'))
    
    page = request.args.get('page', 1, type=int)
    search = request.args.get('search', '', type=str)
    per_page = 10
    
    query = Member.query
    if search:
        query = query.filter(
            Member.name.contains(search) | 
            Member.phone.contains(search)
        )
    
    pagination = query.order_by(Member.id.desc()).paginate(page=page, per_page=per_page, error_out=False)
    
    today = datetime.now().date()
    
    return render_template('members/list.html', 
        pagination=pagination,
        today=today,
        search=search
    )

@members.route('/add', methods=['GET', 'POST'])
@login_required
def add():
    if current_user.role not in ['admin', 'reception']:
        flash('您没有权限访问此页面', 'danger')
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        name = request.form.get('name')
        phone = request.form.get('phone')
        card_type = request.form.get('card_type')
        start_date = datetime.strptime(request.form.get('start_date'), '%Y-%m-%d').date()
        
        if not name or not phone:
            flash('姓名和手机号不能为空', 'danger')
            return redirect(url_for('members.add'))
        
        existing = Member.query.filter_by(phone=phone).first()
        if existing:
            flash('该手机号已存在', 'danger')
            return redirect(url_for('members.add'))
        
        expire_date, remaining_count = calculate_expire_and_count(card_type, start_date)
        
        member = Member(
            name=name,
            phone=phone,
            card_type=card_type,
            start_date=start_date,
            expire_date=expire_date,
            remaining_count=remaining_count,
            status='正常'
        )
        db.session.add(member)
        db.session.flush()
        
        amount = get_card_price(card_type)
        payment = Payment(
            member_id=member.id,
            member_name=name,
            item=f'办卡-{card_type}',
            amount=amount,
            operator=current_user.name
        )
        db.session.add(payment)
        db.session.commit()
        
        flash('会员添加成功', 'success')
        return redirect(url_for('members.list'))
    
    today = datetime.now().date().strftime('%Y-%m-%d')
    return render_template('members/form.html', member=None, today=today)

@members.route('/edit/<int:id>', methods=['GET', 'POST'])
@login_required
def edit(id):
    if current_user.role not in ['admin', 'reception']:
        flash('您没有权限访问此页面', 'danger')
        return redirect(url_for('dashboard'))
    
    member = Member.query.get_or_404(id)
    
    if request.method == 'POST':
        member.name = request.form.get('name')
        member.phone = request.form.get('phone')
        member.status = request.form.get('status')
        
        db.session.commit()
        flash('会员信息更新成功', 'success')
        return redirect(url_for('members.list'))
    
    return render_template('members/form.html', member=member, today=datetime.now().date().strftime('%Y-%m-%d'))

@members.route('/delete/<int:id>', methods=['POST'])
@login_required
def delete(id):
    if not current_user.is_admin():
        flash('只有管理员可以删除会员', 'danger')
        return redirect(url_for('members.list'))
    
    member = Member.query.get_or_404(id)
    db.session.delete(member)
    db.session.commit()
    flash('会员删除成功', 'success')
    return redirect(url_for('members.list'))

@members.route('/renew/<int:id>', methods=['POST'])
@login_required
def renew(id):
    if current_user.role not in ['admin', 'reception']:
        flash('您没有权限执行此操作', 'danger')
        return redirect(url_for('members.list'))
    
    member = Member.query.get_or_404(id)
    renew_type = request.form.get('renew_type')
    
    if renew_type == '原卡类型':
        renew_type = member.card_type
    
    today = datetime.now().date()
    new_start_date = today if member.expire_date < today else member.expire_date
    
    new_expire_date, new_remaining_count = calculate_expire_and_count(
        renew_type, 
        new_start_date,
        member.remaining_count if renew_type == '次卡' else 0
    )
    
    member.expire_date = new_expire_date
    if renew_type == '次卡':
        member.remaining_count = new_remaining_count
    member.status = '正常'
    
    amount = get_card_price(renew_type)
    payment = Payment(
        member_id=member.id,
        member_name=member.name,
        item=f'续费-{renew_type}',
        amount=amount,
        operator=current_user.name
    )
    db.session.add(payment)
    db.session.commit()
    
    flash(f'续费成功！新到期日：{new_expire_date}', 'success')
    return redirect(url_for('members.list'))

@members.route('/api/get/<int:id>')
@login_required
def api_get(id):
    if current_user.role not in ['admin', 'reception']:
        return jsonify({'error': '无权限'}), 403
    
    member = Member.query.get_or_404(id)
    return jsonify({
        'id': member.id,
        'name': member.name,
        'phone': member.phone,
        'card_type': member.card_type,
        'start_date': member.start_date.strftime('%Y-%m-%d'),
        'expire_date': member.expire_date.strftime('%Y-%m-%d'),
        'remaining_count': member.remaining_count,
        'status': member.status
    })

def calculate_expire_and_count(card_type, start_date, existing_count=0):
    if card_type == '月卡':
        expire_date = start_date + timedelta(days=30)
        return expire_date, 0
    elif card_type == '季卡':
        expire_date = start_date + timedelta(days=90)
        return expire_date, 0
    elif card_type == '年卡':
        expire_date = start_date + timedelta(days=365)
        return expire_date, 0
    elif card_type == '次卡':
        expire_date = start_date + timedelta(days=90)
        return expire_date, existing_count + 20
    return start_date, 0

def get_card_price(card_type):
    prices = {
        '月卡': 399,
        '季卡': 999,
        '年卡': 2999,
        '次卡': 599
    }
    return prices.get(card_type, 0)
