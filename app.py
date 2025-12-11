from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_sqlalchemy import SQLAlchemy
from flask_mail import Mail, Message
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash
from sqlalchemy import or_
import os
import random
from datetime import datetime, timedelta

app = Flask(__name__)
app.secret_key = 'super_secret_key_oqium_final_v11'

# --- БАПТАУЛАР ---
UPLOAD_FOLDER = 'static/uploads'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///ski_resort.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# --- ПОШТА БАПТАУЛАРЫ (Gmail үшін) ---
app.config['MAIL_SERVER'] = 'smtp.gmail.com'
app.config['MAIL_PORT'] = 587
app.config['MAIL_USE_TLS'] = True

# !!! ОСЫ ЕКІ ЖОЛДЫ ДҰРЫСТАП ТОЛТЫРЫҢЫЗ !!!
app.config['MAIL_USERNAME'] = 'ulukbekovichnureke@gmail.com'  # <-- Жіберуші пошта (Админ поштасы)
app.config['MAIL_PASSWORD'] = 'qnhq raop msky idwt'  # <-- 16 таңбалы App Password

db = SQLAlchemy(app)
mail = Mail(app)


# --- МОДЕЛЬДЕР ---
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    name = db.Column(db.String(100))
    is_admin = db.Column(db.Boolean, default=False)


class Product(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    category = db.Column(db.String(50), nullable=False)
    price = db.Column(db.Integer, nullable=False)
    image = db.Column(db.String(100), nullable=False)


class Trail(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    difficulty = db.Column(db.String(50), nullable=False)
    status = db.Column(db.String(20), default='Open')
    # ЖАҢА: Трасса суреті
    image = db.Column(db.String(100), default='default_trail.jpg')


class Announcement(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    content = db.Column(db.Text, nullable=False)
    date_posted = db.Column(db.DateTime, default=datetime.utcnow)


class Booking(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_email = db.Column(db.String(120))
    product_name = db.Column(db.String(100))
    rent_hours = db.Column(db.Integer)
    total_price = db.Column(db.Integer)
    date_booked = db.Column(db.DateTime, default=datetime.now)
    return_time = db.Column(db.DateTime)


class PaymentInfo(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_email = db.Column(db.String(120))
    card_hash = db.Column(db.String(255))
    card_holder = db.Column(db.String(100))
    amount_paid = db.Column(db.Integer)
    payment_date = db.Column(db.DateTime, default=datetime.now)


with app.app_context():
    db.create_all()


# --- ЛОГИКА ---

@app.route('/')
def index():
    query = Product.query
    search_query = request.args.get('q')
    if search_query:
        query = query.filter(or_(Product.name.ilike(f'%{search_query}%'), Product.category.ilike(f'%{search_query}%')))

    category_filter = request.args.get('category')
    if category_filter:
        query = query.filter_by(category=category_filter)

    sort_option = request.args.get('sort')
    if sort_option == 'price_asc':
        query = query.order_by(Product.price.asc())
    elif sort_option == 'price_desc':
        query = query.order_by(Product.price.desc())

    products = query.all()
    trails = Trail.query.all()
    announcements = Announcement.query.order_by(Announcement.date_posted.desc()).all()

    recent_ids = session.get('recently_viewed', [])
    recent_products = [Product.query.get(pid) for pid in recent_ids if Product.query.get(pid)]

    return render_template('index.html', products=products, trails=trails, announcements=announcements,
                           recent_products=recent_products)


# --- ЛОГИН ЖӘНЕ ПОШТА ---
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        # 1. Қолданушы енгізген поштаны аламыз
        email_to_send = request.form['email']
        action_type = request.form.get('action_type')

        if action_type == 'register':
            name = request.form.get('name')
            if User.query.filter_by(email=email_to_send).first():
                flash('Бұл Email тіркелген! Кіруді таңдаңыз.', 'error')
                return redirect(url_for('login'))
            session['reg_name'] = name
            session['is_registering'] = True
        else:
            session['is_registering'] = False

        code = random.randint(1000, 9999)
        session['auth_email'] = email_to_send
        session['auth_code'] = str(code)

        # 2. ХАТ ЖІБЕРУ
        try:
            msg = Message('Ski Resort - Кіру коды',
                          sender=app.config['MAIL_USERNAME'],
                          recipients=[email_to_send])

            msg.body = f"Сәлеметсіз бе!\n\nСіздің кодыңыз: {code}\n\nРахмет!"
            mail.send(msg)

            flash(f'Код {email_to_send} поштасына сәтті жіберілді!', 'success')
            return redirect(url_for('verify'))

        except Exception as e:
            print("Mail Error:", e)
            flash('Қате! Хат жіберілмеді. App Password дұрыс па?', 'error')
            return redirect(url_for('login'))

    return render_template('login.html')


@app.route('/verify', methods=['GET', 'POST'])
def verify():
    if request.method == 'POST':
        code = request.form['code']
        if code == session.get('auth_code'):
            email = session.get('auth_email')
            user = User.query.filter_by(email=email).first()

            if not user:
                name = session.get('reg_name', 'User')
                user = User(email=email, name=name)
                if User.query.count() == 0: user.is_admin = True
                db.session.add(user)
                db.session.commit()
                flash('Тіркелу сәтті!', 'success')

            session['user_id'] = user.id
            session['user_email'] = user.email
            session['is_admin'] = user.is_admin
            session.pop('auth_code', None)

            return redirect(url_for('index'))
        else:
            flash('Қате код! Қайта теріңіз.', 'error')
    return render_template('verify.html')


@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))


# --- КОРЗИНА ФУНКЦИЯЛАРЫ ---

@app.route('/add_to_cart/<int:product_id>')
def add_to_cart(product_id):
    if 'cart' not in session: session['cart'] = []
    cart = session['cart']
    cart.append(product_id)
    session['cart'] = cart

    if 'recently_viewed' not in session: session['recently_viewed'] = []
    recent = session['recently_viewed']
    if product_id in recent: recent.remove(product_id)
    recent.insert(0, product_id)
    session['recently_viewed'] = recent

    flash('Себетке салынды!', 'success')
    return redirect(request.referrer or url_for('index'))


@app.route('/cart')
def view_cart():
    cart_ids = session.get('cart', [])
    products = []
    total = 0
    if cart_ids:
        for pid in cart_ids:
            p = Product.query.get(pid)
            if p:
                products.append(p)
                total += p.price
    return render_template('cart.html', products=products, total=total)


@app.route('/remove_from_cart/<int:product_id>')
def remove_from_cart(product_id):
    cart = session.get('cart', [])
    if product_id in cart:
        cart.remove(product_id)
        session['cart'] = cart
    return redirect(url_for('view_cart'))


@app.route('/checkout', methods=['GET', 'POST'])
def checkout():
    if 'user_id' not in session: return redirect(url_for('login'))

    cart_ids = session.get('cart', [])
    products = [Product.query.get(pid) for pid in cart_ids if Product.query.get(pid)]
    base_total = sum(p.price for p in products)

    if request.method == 'POST':
        birth_year = int(request.form.get('birth_year'))
        age = datetime.now().year - birth_year
        has_parent = request.form.get('has_parent')

        if age < 16 and not has_parent:
            flash('16 жасқа толмағандарға рұқсат жоқ!', 'error')
            return redirect(url_for('checkout'))

        rent_hours = int(request.form.get('rent_hours'))
        multiplier = 1.0
        if rent_hours == 6:
            multiplier = 1.2
        elif rent_hours == 12:
            multiplier = 1.5
        elif rent_hours == 24:
            multiplier = 2.0
        elif rent_hours == 48:
            multiplier = 3.5

        final_total = int(base_total * multiplier)
        now = datetime.now()
        deadline = now + timedelta(hours=rent_hours)

        user_email = session.get('user_email', 'Unknown')
        card_number = request.form.get('card_number')
        card_holder = request.form.get('card_holder')
        hashed_card = generate_password_hash(card_number)

        new_payment = PaymentInfo(
            user_email=user_email, card_hash=hashed_card, card_holder=card_holder, amount_paid=final_total
        )
        db.session.add(new_payment)

        for p in products:
            item_price = int(p.price * multiplier)
            new_booking = Booking(
                user_email=user_email, product_name=p.name, rent_hours=rent_hours,
                total_price=item_price, date_booked=now, return_time=deadline
            )
            db.session.add(new_booking)

        db.session.commit()
        session.pop('cart', None)
        return render_template('success.html', age=age, hours=rent_hours, total_paid=final_total, deadline=deadline)

    return render_template('payment.html', products=products, total=base_total)


@app.route('/admin', methods=['GET', 'POST'])
def admin():
    if not session.get('is_admin'): return redirect(url_for('index'))

    if request.method == 'POST':
        action = request.form.get('action')

        if action == 'add_product':
            file = request.files['image']
            filename = secure_filename(file.filename)
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
            db.session.add(
                Product(name=request.form['name'], category=request.form['category'], price=request.form['price'],
                        image=filename))

        elif action == 'update_product':
            prod = Product.query.get(request.form.get('id'))
            if prod:
                prod.name = request.form.get('name')
                prod.price = request.form.get('price')
                prod.category = request.form.get('category')
                if request.files.get('image'):
                    file = request.files['image']
                    filename = secure_filename(file.filename)
                    file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
                    prod.image = filename

        elif action == 'add_trail':
            # Трасса суретін жүктеу логикасы
            image_filename = 'default_trail.jpg'
            if 'image' in request.files and request.files['image'].filename != '':
                file = request.files['image']
                image_filename = secure_filename(file.filename)
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], image_filename))

            db.session.add(
                Trail(name=request.form['name'], difficulty=request.form['difficulty'], status=request.form['status'],
                      image=image_filename))


        elif action == 'add_news':
            db.session.add(Announcement(title=request.form['title'], content=request.form['content']))

        elif action == 'delete_product':
            Product.query.filter_by(id=request.form['id']).delete()

        db.session.commit()
        return redirect(url_for('admin'))

    bookings = Booking.query.order_by(Booking.date_booked.desc()).all()
    return render_template('admin.html', products=Product.query.all(), trails=Trail.query.all(), bookings=bookings)


if __name__ == '__main__':
    app.run(debug=True)