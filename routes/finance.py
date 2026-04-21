from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from datetime import datetime
from models import Member, Payment, db

finance = Blueprint('finance', __name__)

@finance.route('/')
@login_required
def list():
    if current_user.role not in ['admin', 'reception']:
        flash('您没有权限访问此页面', 'danger')
        return redirect(url_for('dashboard'))
    
    page = request.args.get('page', 1, type=int)
    search = request.args.get('search', '', type=str)
    per_page = 10
    
    query = Payment.query
    if search:
        query = query.filter(
            Payment.member_name.contains(search) | 
            Payment.item.contains(search)
        )
    
    pagination = query.order_by(Payment.pay_time.desc()).paginate(page=page, per_page=per_page, error_out=False)
    
    total_amount = db.session.query(db.func.sum(Payment.amount)).scalar() or 0
    
    return render_template('finance/list.html', 
        pagination=pagination,
        search=search,
        total_amount=total_amount
    )

@finance.route('/add', methods=['GET', 'POST'])
@login_required
def add():
    if current_user.role not in ['admin', 'reception']:
        flash('您没有权限访问此页面', 'danger')
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        member_name = request.form.get('member_name')
        member_id = request.form.get('member_id', type=int) or None
        item = request.form.get('item')
        amount = request.form.get('amount', type=float)
        
        if not member_name or not item or not amount:
            flash('请填写完整信息', 'danger')
            return redirect(url_for('finance.add'))
        
        payment = Payment(
            member_id=member_id,
            member_name=member_name,
            item=item,
            amount=amount,
            operator=current_user.name
        )
        db.session.add(payment)
        db.session.commit()
        
        flash('收费记录添加成功', 'success')
        return redirect(url_for('finance.list'))
    
    members = Member.query.filter_by(status='正常').all()
    return render_template('finance/form.html', payment=None, members=members)

@finance.route('/edit/<int:id>', methods=['GET', 'POST'])
@login_required
def edit(id):
    if not current_user.is_admin():
        flash('只有管理员可以编辑收费记录', 'danger')
        return redirect(url_for('finance.list'))
    
    payment = Payment.query.get_or_404(id)
    
    if request.method == 'POST':
        payment.member_name = request.form.get('member_name')
        payment.member_id = request.form.get('member_id', type=int) or None
        payment.item = request.form.get('item')
        payment.amount = request.form.get('amount', type=float)
        
        db.session.commit()
        flash('收费记录更新成功', 'success')
        return redirect(url_for('finance.list'))
    
    members = Member.query.filter_by(status='正常').all()
    return render_template('finance/form.html', payment=payment, members=members)

@finance.route('/delete/<int:id>', methods=['POST'])
@login_required
def delete(id):
    if not current_user.is_admin():
        flash('只有管理员可以删除收费记录', 'danger')
        return redirect(url_for('finance.list'))
    
    payment = Payment.query.get_or_404(id)
    db.session.delete(payment)
    db.session.commit()
    flash('收费记录删除成功', 'success')
    return redirect(url_for('finance.list'))
