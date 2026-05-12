import os
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, flash, abort
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'dev-secret-key')
app.config['SQLALCHEMY_DATABASE_URI'] = os.getenv('DATABASE_URL', 'sqlite:///marketplace.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'

# ─── Models ───────────────────────────────────────────────────────────────
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    items = db.relationship('Item', backref='owner', lazy=True)
    interests = db.relationship('Interest', backref='user', lazy=True)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

class Category(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True, nullable=False)
    items = db.relationship('Item', backref='category', lazy=True)

class Item(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False)
    price = db.Column(db.Integer, nullable=False, default=0)  # in tokens
    image_url = db.Column(db.String(300), default='')
    sold = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    category_id = db.Column(db.Integer, db.ForeignKey('category.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    interests = db.relationship('Interest', backref='item', lazy=True, cascade='all, delete-orphan')

class Interest(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    item_id = db.Column(db.Integer, db.ForeignKey('item.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    __table_args__ = (db.UniqueConstraint('user_id', 'item_id'),)

@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))

# ─── Seed data ────────────────────────────────────────────────────────────
def seed_data():
    if Category.query.first() is not None:
        return  # already seeded
    
    # Create categories
    cat_apps = Category(name='Apps')
    cat_tools = Category(name='Tools')
    cat_services = Category(name='Services')
    cat_other = Category(name='Other')
    db.session.add_all([cat_apps, cat_tools, cat_services, cat_other])
    db.session.commit()

    # Create default admin user
    admin = User(username='admin')
    admin.set_password('admin')
    db.session.add(admin)
    db.session.commit()

    # Seed items based on source material
    seed_items = [
        {
            'title': 'Cino – Auto Bill Splitter',
            'description': 'The first expense sharing app that splits bills automatically. No more manual logging or chasing friends. Simply snap a receipt and Cino does the rest.',
            'price': 50,
            'category': cat_apps,
            'owner': admin
        },
        {
            'title': 'Settle Up – Expense Split',
            'description': 'Track shared expenses with friends and family. Settle debts fast with minimal transactions. No account needed, data stays on your device.',
            'price': 30,
            'category': cat_apps,
            'owner': admin
        },
        {
            'title': 'Splitwise Premium Account',
            'description': 'Free yourself from the stress of IOUs. Splitwise organizes group bills for households, trips, and more. This listing is for a premium account (1 year).',
            'price': 20,
            'category': cat_apps,
            'owner': admin
        },
        {
            'title': 'Tricount – Split & Settle Bills',
            'description': 'Easiest way to split costs, manage group expenses, and settle balances with friends, roomies, or your partner. Works offline.',
            'price': 25,
            'category': cat_apps,
            'owner': admin
        },
        {
            'title': 'Kittysplit – Group Expense Manager',
            'description': 'Smartly manage debts between friends. No registration, no password, totally free. Great for flatmates and travelers.',
            'price': 15,
            'category': cat_apps,
            'owner': admin
        },
        {
            'title': 'Splid – Split Group Bills',
            'description': 'Perfect for vacations, roommates or your relationship. Enter all shared expenses and Splid shows who owes whom. Works offline, multi-currency.',
            'price': 20,
            'category': cat_apps,
            'owner': admin
        },
        {
            'title': 'SplitEasy – Bill Splitter',
            'description': 'Split bills easily with friends and family. Track shared expenses, settle debts fast, and stay stress-free with simple expense splitting.',
            'price': 10,
            'category': cat_apps,
            'owner': admin
        },
        {
            'title': 'SplitMyExpenses – Automated Import',
            'description': 'Link your bank account and automatically import transactions. AI-powered receipt scanning and itemization. Supports CSV import.',
            'price': 40,
            'category': cat_tools,
            'owner': admin
        },
    ]
    for s in seed_items:
        item = Item(
            title=s['title'],
            description=s['description'],
            price=s['price'],
            category=s['category'],
            owner=s['owner']
        )
        db.session.add(item)
    db.session.commit()

# ─── Routes ───────────────────────────────────────────────────────────────
@app.route('/')
def index():
    seed_data()  # ensure seed on first visit
    q = request.args.get('q', '')
    category_id = request.args.get('category', type=int)
    items = Item.query
    if q:
        items = items.filter(Item.title.ilike(f'%{q}%') | Item.description.ilike(f'%{q}%'))
    if category_id:
        items = items.filter_by(category_id=category_id)
    items = items.order_by(Item.created_at.desc()).all()
    categories = Category.query.all()
    return render_template('index.html', items=items, categories=categories, current_q=q, current_category=category_id)

@app.route('/items/<int:item_id>')
def item_detail(item_id):
    item = db.session.get(Item, item_id)
    if not item:
        abort(404)
    user_interested = False
    if current_user.is_authenticated:
        interest = Interest.query.filter_by(user_id=current_user.id, item_id=item.id).first()
        user_interested = interest is not None
    return render_template('item.html', item=item, user_interested=user_interested)

@app.route('/items/new', methods=['GET', 'POST'])
@login_required
def new_item():
    categories = Category.query.all()
    if request.method == 'POST':
        title = request.form.get('title', '').strip()
        description = request.form.get('description', '').strip()
        price = request.form.get('price', type=int, default=0)
        category_id = request.form.get('category_id', type=int)
        if not title or not description or not category_id:
            flash('Title, description, and category are required.', 'danger')
            return render_template('new_item.html', categories=categories)
        category = db.session.get(Category, category_id)
        if not category:
            flash('Invalid category.', 'danger')
            return render_template('new_item.html', categories=categories)
        item = Item(
            title=title,
            description=description,
            price=price,
            category=category,
            owner=current_user
        )
        db.session.add(item)
        db.session.commit()
        flash('Item posted successfully!', 'success')
        return redirect(url_for('item_detail', item_id=item.id))
    return render_template('new_item.html', categories=categories)

@app.route('/items/<int:item_id>/interest', methods=['POST'])
@login_required
def toggle_interest(item_id):
    item = db.session.get(Item, item_id)
    if not item:
        abort(404)
    existing = Interest.query.filter_by(user_id=current_user.id, item_id=item.id).first()
    if existing:
        db.session.delete(existing)
        flash('Interest removed.', 'info')
    else:
        interest = Interest(user_id=current_user.id, item_id=item.id)
        db.session.add(interest)
        flash('You expressed interest!', 'success')
    db.session.commit()
    return redirect(url_for('item_detail', item_id=item.id))

@app.route('/items/<int:item_id>/sold', methods=['POST'])
@login_required
def mark_sold(item_id):
    item = db.session.get(Item, item_id)
    if not item:
        abort(404)
    if item.owner != current_user:
        abort(403)
    item.sold = not item.sold
    db.session.commit()
    flash('Item status updated.', 'info')
    return redirect(url_for('item_detail', item_id=item.id))

# ─── Auth routes ──────────────────────────────────────────────────────────
@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        confirm = request.form.get('confirm', '')
        if not username or not password:
            flash('Username and password are required.', 'danger')
            return render_template('register.html')
        if password != confirm:
            flash('Passwords do not match.', 'danger')
            return render_template('register.html')
        if User.query.filter_by(username=username).first():
            flash('Username already taken.', 'danger')
            return render_template('register.html')
        user = User(username=username)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        login_user(user)
        flash('Registration successful!', 'success')
        return redirect(url_for('index'))
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        user = User.query.filter_by(username=username).first()
        if not user or not user.check_password(password):
            flash('Invalid username or password.', 'danger')
            return render_template('login.html')
        login_user(user)
        next_page = request.args.get('next')
        flash('Logged in successfully.', 'success')
        return redirect(next_page or url_for('index'))
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out.', 'info')
    return redirect(url_for('index'))

# ─── Run ──────────────────────────────────────────────────────────────────
if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)
