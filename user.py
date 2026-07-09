import os
import re
from datetime import datetime
from functools import wraps

from flask import (
    Flask, render_template, request, redirect, flash, url_for, session, g
)
import psycopg2
from psycopg2.extras import RealDictCursor
from werkzeug.security import generate_password_hash, check_password_hash

# Load a local .env file if python-dotenv is installed (no-op in production).
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

app = Flask(__name__)  # server instance
app.secret_key = os.environ.get('SECRET_KEY', 'dev-secret-change-me')

# --- Admin credentials (override with env vars in production) ---
ADMIN_USERNAME = os.environ.get('ADMIN_USERNAME', 'admin')
ADMIN_PASSWORD = os.environ.get('ADMIN_PASSWORD', 'admin123')

# --- Database: a single DATABASE_URL (Neon / Supabase / Render style),
#     or fall back to individual PG* variables for local dev. ---
DATABASE_URL = os.environ.get('DATABASE_URL')
PG_CONFIG = dict(
    host=os.environ.get('PGHOST', 'localhost'),
    dbname=os.environ.get('PGDATABASE', 'bookstore'),
    user=os.environ.get('PGUSER', 'postgres'),
    password=os.environ.get('PGPASSWORD', 'postgres'),
    port=int(os.environ.get('PGPORT', 5432)),
)


# ============================================================
#  Per-request DB connection (opened lazily, closed after each request —
#  safe under multi-worker / threaded production servers).
# ============================================================
def get_db():
    if 'db' not in g:
        g.db = psycopg2.connect(DATABASE_URL) if DATABASE_URL else psycopg2.connect(**PG_CONFIG)
    return g.db


@app.teardown_appcontext
def close_db(exception=None):
    db = g.pop('db', None)
    if db is not None:
        db.close()


def query_all(sql, params=()):
    cur = get_db().cursor(cursor_factory=RealDictCursor)
    cur.execute(sql, params)
    rows = cur.fetchall()
    cur.close()
    return rows


def query_one(sql, params=()):
    cur = get_db().cursor(cursor_factory=RealDictCursor)
    cur.execute(sql, params)
    row = cur.fetchone()
    cur.close()
    return row


def execute(sql, params=()):
    conn = get_db()
    cur = conn.cursor()
    cur.execute(sql, params)
    conn.commit()
    cur.close()


def now_str():
    return datetime.now().strftime('%Y-%m-%d %H:%M:%S')


def next_order_id():
    # order_ID values are sequential numeric strings (101, 102, ...)
    row = query_one("SELECT COALESCE(MAX(CAST(order_id AS INTEGER)), 100) + 1 AS n FROM orders")
    return str(row['n'])


def make_user_id(email):
    # user_id is a short human-readable string derived from the email (max 20 chars).
    base = re.sub(r'[^a-zA-Z0-9._]', '', (email or '').split('@')[0]).lower()[:20] or 'user'
    candidate = base
    i = 1
    while query_one("SELECT user_id FROM users WHERE user_id=%s", (candidate,)):
        suffix = str(i)
        candidate = base[:20 - len(suffix)] + suffix
        i += 1
    return candidate


# ============================================================
#  Auth decorators
# ============================================================
def login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please log in to continue.')
            return redirect(url_for('login', next=request.path))
        return f(*args, **kwargs)
    return wrapper


def admin_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not session.get('is_admin'):
            return redirect(url_for('admin_login'))
        return f(*args, **kwargs)
    return wrapper


# Expose cart count / current user / admin flag to every template.
@app.context_processor
def inject_globals():
    count = 0
    if 'user_id' in session:
        row = query_one(
            "SELECT COALESCE(SUM(quantity), 0) AS c FROM shopping_cart WHERE user_ID=%s",
            (session['user_id'],),
        )
        count = int(row['c']) if row else 0
    return dict(
        cart_count=count,
        current_user_name=session.get('user_name'),
        is_admin=session.get('is_admin', False),
    )


# ============================================================
#  STOREFRONT (customer facing)
# ============================================================
@app.get('/')
def home():
    q = request.args.get('q', '').strip()
    genre = request.args.get('genre', '').strip()

    sql = "SELECT * FROM books WHERE 1=1"
    params = []
    if q:
        sql += " AND (title ILIKE %s OR genre ILIKE %s OR publisher ILIKE %s)"
        like = f"%{q}%"
        params += [like, like, like]
    if genre:
        sql += " AND genre=%s"
        params.append(genre)
    sql += " ORDER BY title"

    books = query_all(sql, params)
    genres = [r['genre'] for r in query_all(
        "SELECT DISTINCT genre FROM books WHERE genre IS NOT NULL AND genre <> '' ORDER BY genre"
    )]
    return render_template('store_home.html', title="Browse Books",
                           books=books, genres=genres, q=q, active_genre=genre)


@app.get('/book/<isbn>')
def book_detail(isbn):
    book = query_one("SELECT * FROM books WHERE isbn=%s", (isbn,))
    if not book:
        flash('That book could not be found.')
        return redirect(url_for('home'))
    return render_template('store_book.html', title=book['title'], book=book)


@app.post('/cart/add')
@login_required
def cart_add():
    isbn = request.form.get('isbn')
    try:
        qty = int(request.form.get('quantity', 1))
    except (TypeError, ValueError):
        qty = 1
    qty = max(1, qty)

    book = query_one("SELECT * FROM books WHERE isbn=%s", (isbn,))
    if not book:
        flash('That book could not be found.')
        return redirect(url_for('home'))

    existing = query_one(
        "SELECT quantity FROM shopping_cart WHERE user_ID=%s AND isbn=%s",
        (session['user_id'], isbn),
    )
    new_qty = (existing['quantity'] if existing else 0) + qty
    if new_qty > book['stock_quantity']:
        new_qty = book['stock_quantity']
        flash(f"Only {book['stock_quantity']} in stock — cart updated to the maximum.")
    else:
        flash(f"“{book['title']}” added to your cart.")

    if existing:
        execute("UPDATE shopping_cart SET quantity=%s WHERE user_ID=%s AND isbn=%s",
                (new_qty, session['user_id'], isbn))
    else:
        execute("INSERT INTO shopping_cart (user_ID, isbn, quantity) VALUES (%s, %s, %s)",
                (session['user_id'], isbn, new_qty))
    return redirect(request.referrer or url_for('home'))


@app.get('/cart')
@login_required
def cart_view():
    items = query_all(
        """SELECT c.isbn, c.quantity, b.title, b.price, b.stock_quantity,
                  (c.quantity * b.price) AS subtotal
           FROM shopping_cart c JOIN books b ON c.isbn = b.isbn
           WHERE c.user_ID = %s ORDER BY b.title""",
        (session['user_id'],),
    )
    total = sum(float(i['subtotal']) for i in items)
    return render_template('store_cart.html', title="Your Cart", items=items, total=total)


@app.post('/cart/update')
@login_required
def cart_update():
    isbn = request.form.get('isbn')
    try:
        qty = int(request.form.get('quantity', 1))
    except (TypeError, ValueError):
        qty = 1
    if qty <= 0:
        execute("DELETE FROM shopping_cart WHERE user_ID=%s AND isbn=%s",
                (session['user_id'], isbn))
    else:
        execute("UPDATE shopping_cart SET quantity=%s WHERE user_ID=%s AND isbn=%s",
                (qty, session['user_id'], isbn))
    return redirect(url_for('cart_view'))


@app.post('/cart/remove')
@login_required
def cart_remove():
    isbn = request.form.get('isbn')
    execute("DELETE FROM shopping_cart WHERE user_ID=%s AND isbn=%s",
            (session['user_id'], isbn))
    flash('Item removed from cart.')
    return redirect(url_for('cart_view'))


@app.get('/checkout')
@login_required
def checkout():
    items = query_all(
        """SELECT c.isbn, c.quantity, b.title, b.price,
                  (c.quantity * b.price) AS subtotal
           FROM shopping_cart c JOIN books b ON c.isbn = b.isbn
           WHERE c.user_ID = %s ORDER BY b.title""",
        (session['user_id'],),
    )
    if not items:
        flash('Your cart is empty.')
        return redirect(url_for('cart_view'))
    total = sum(float(i['subtotal']) for i in items)
    user = query_one("SELECT * FROM users WHERE user_id=%s", (session['user_id'],))
    return render_template('store_checkout.html', title="Checkout",
                           items=items, total=total, user=user)


@app.post('/checkout')
@login_required
def place_order():
    items = query_all(
        """SELECT c.isbn, c.quantity, b.price, b.stock_quantity
           FROM shopping_cart c JOIN books b ON c.isbn = b.isbn
           WHERE c.user_ID = %s""",
        (session['user_id'],),
    )
    if not items:
        flash('Your cart is empty.')
        return redirect(url_for('cart_view'))

    shipping = request.form.get('shipping_address', '').strip()
    if shipping:
        execute("UPDATE users SET shipping_address=%s WHERE user_id=%s",
                (shipping, session['user_id']))

    order_id = next_order_id()
    total = sum(float(i['price']) * i['quantity'] for i in items)
    execute(
        "INSERT INTO orders (order_ID, user_ID, order_date, order_status, total_amount) "
        "VALUES (%s, %s, %s, %s, %s)",
        (order_id, session['user_id'], now_str()[:10], 'Pending', total),
    )
    for i in items:
        execute("INSERT INTO order_items (order_ID, isbn, quantity, price) VALUES (%s, %s, %s, %s)",
                (order_id, i['isbn'], i['quantity'], i['price']))
        execute("UPDATE books SET stock_quantity = GREATEST(stock_quantity - %s, 0) WHERE isbn=%s",
                (i['quantity'], i['isbn']))
    execute("DELETE FROM shopping_cart WHERE user_ID=%s", (session['user_id'],))

    flash(f'Order placed! Your order ID is {order_id}.')
    return redirect(url_for('home'))


# ============================================================
#  CUSTOMER AUTH
# ============================================================
@app.get('/register')
def register():
    return render_template('store_register.html', title="Create Account")


@app.post('/register')
def register_post():
    name = request.form.get('name', '').strip()
    email = request.form.get('email', '').strip()
    password = request.form.get('password', '')
    phone = request.form.get('phone', '').strip()
    shipping = request.form.get('shipping_address', '').strip()

    if not (name and email and password):
        flash('Name, email and password are required.')
        return redirect(url_for('register'))

    if query_one("SELECT user_id FROM users WHERE email=%s", (email,)):
        flash('An account with that email already exists.')
        return redirect(url_for('register'))

    user_id = make_user_id(email)
    execute(
        "INSERT INTO users (user_id, name, email, phone, shipping_address, password, last_login) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s)",
        (user_id, name, email, phone, shipping, generate_password_hash(password), now_str()),
    )
    session['user_id'] = user_id
    session['user_name'] = name
    flash(f'Welcome, {name}! Your account is ready.')
    return redirect(url_for('home'))


@app.get('/login')
def login():
    return render_template('store_login.html', title="Log In")


@app.post('/login')
def login_post():
    email = request.form.get('email', '').strip()
    password = request.form.get('password', '')
    user = query_one("SELECT * FROM users WHERE email=%s", (email,))

    ok = False
    if user:
        stored = user['password'] or ''
        try:
            ok = check_password_hash(stored, password)
        except ValueError:
            ok = False
        # Legacy plaintext rows (pre-hashing): accept once, then upgrade to a hash.
        if not ok and stored and stored == password:
            ok = True
            execute("UPDATE users SET password=%s WHERE user_id=%s",
                    (generate_password_hash(password), user['user_id']))

    if not ok:
        flash('Invalid email or password.')
        return redirect(url_for('login'))

    session['user_id'] = user['user_id']
    session['user_name'] = user['name']
    execute("UPDATE users SET last_login=%s WHERE user_id=%s", (now_str(), user['user_id']))
    flash(f"Welcome back, {user['name']}!")
    nxt = request.args.get('next')
    return redirect(nxt or url_for('home'))


@app.get('/logout')
def logout():
    session.pop('user_id', None)
    session.pop('user_name', None)
    flash('You have been logged out.')
    return redirect(url_for('home'))


# ============================================================
#  ADMIN AUTH
# ============================================================
@app.get('/admin/login')
def admin_login():
    return render_template('admin_login.html', title="Admin Login")


@app.post('/admin/login')
def admin_login_post():
    if (request.form.get('username') == ADMIN_USERNAME
            and request.form.get('password') == ADMIN_PASSWORD):
        session['is_admin'] = True
        return redirect(url_for('admin_home'))
    flash('Invalid admin credentials.')
    return redirect(url_for('admin_login'))


@app.get('/admin/logout')
def admin_logout():
    session.pop('is_admin', None)
    return redirect(url_for('admin_login'))


# ============================================================
#  ADMIN DASHBOARD
# ============================================================
@app.get('/admin')
@admin_required
def admin_home():
    stats = {
        'users': query_one("SELECT COUNT(*) AS c FROM users")['c'],
        'books': query_one("SELECT COUNT(*) AS c FROM books")['c'],
        'orders': query_one("SELECT COUNT(*) AS c FROM orders")['c'],
        'revenue': query_one("SELECT COALESCE(SUM(total_amount), 0) AS c FROM orders")['c'],
        'low_stock': query_one("SELECT COUNT(*) AS c FROM books WHERE stock_quantity < 5")['c'],
        'cart_items': query_one("SELECT COALESCE(SUM(quantity), 0) AS c FROM shopping_cart")['c'],
    }
    return render_template('admin_home.html', title="Admin Dashboard", stats=stats)


# ---------------- admin: users ----------------
@app.get('/admin/users')
@admin_required
def admin_users():
    data = query_all("SELECT * FROM users")
    return render_template('index.html', users1=data, title="Users Data")


@app.get('/admin/users/add')
@admin_required
def admin_user_form():
    return render_template('add_user.html', title="Add User")


@app.post('/admin/users/add')
@admin_required
def admin_user_add():
    # Admin can set a user_id (matching the store's convention); fall back to one
    # derived from the email if left blank.
    user_id = (request.form.get('user_id') or '').strip() or make_user_id(request.form.get('email'))
    execute(
        "INSERT INTO users (user_id, name, email, phone, shipping_address, password, last_login) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s)",
        (user_id, request.form.get('name'), request.form.get('email'),
         request.form.get('phone'), request.form.get('shipping_address'),
         generate_password_hash(request.form.get('password', '')),
         request.form.get('last_login') or now_str()),
    )
    flash(f'User {request.form.get("name")} added.')
    return redirect(url_for('admin_users'))


@app.post('/admin/users/update')
@admin_required
def admin_user_update():
    user_id = request.form.get('user_id')
    password = request.form.get('password')
    if password:  # only change the password when a new one is supplied
        execute(
            "UPDATE users SET name=%s, email=%s, phone=%s, shipping_address=%s, "
            "last_login=%s, password=%s WHERE user_id=%s",
            (request.form.get('name'), request.form.get('email'), request.form.get('phone'),
             request.form.get('shipping_address'), request.form.get('last_login'),
             generate_password_hash(password), user_id),
        )
    else:
        execute(
            "UPDATE users SET name=%s, email=%s, phone=%s, shipping_address=%s, "
            "last_login=%s WHERE user_id=%s",
            (request.form.get('name'), request.form.get('email'), request.form.get('phone'),
             request.form.get('shipping_address'), request.form.get('last_login'), user_id),
        )
    flash(f'User {user_id} updated.')
    return redirect(url_for('admin_users'))


@app.get('/admin/users/delete/<user_id>')
@admin_required
def admin_user_delete(user_id):
    execute("DELETE FROM users WHERE user_id=%s", (user_id,))
    flash('User deleted.')
    return redirect(url_for('admin_users'))


# ---------------- admin: books ----------------
@app.get('/admin/books')
@admin_required
def admin_books():
    data = query_all("SELECT * FROM books")
    return render_template('index2.html', books=data, title="Books Data")


@app.get('/admin/books/add')
@admin_required
def admin_book_form():
    return render_template('add_book.html', title="Add Books")


@app.post('/admin/books/add')
@admin_required
def admin_book_add():
    execute(
        "INSERT INTO books (isbn, title, publisher, publication_year, genre, language, price, stock_quantity) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
        (request.form.get('isbn'), request.form.get('title'), request.form.get('publisher'),
         request.form.get('publication_year') or None, request.form.get('genre'),
         request.form.get('language'), request.form.get('price') or 0,
         request.form.get('stock_quantity') or 0),
    )
    flash(f"Book added successfully ({request.form.get('isbn')})")
    return redirect(url_for('admin_books'))


@app.post('/admin/books/update')
@admin_required
def admin_book_update():
    execute(
        "UPDATE books SET title=%s, publisher=%s, publication_year=%s, genre=%s, "
        "language=%s, price=%s, stock_quantity=%s WHERE isbn=%s",
        (request.form.get('title'), request.form.get('publisher'),
         request.form.get('publication_year'), request.form.get('genre'),
         request.form.get('language'), request.form.get('price'),
         request.form.get('stock_quantity'), request.form.get('isbn')),
    )
    flash(f"Book {request.form.get('isbn')} updated.")
    return redirect(url_for('admin_books'))


@app.get('/admin/books/delete/<isbn>')
@admin_required
def admin_book_delete(isbn):
    execute("DELETE FROM books WHERE isbn=%s", (isbn,))
    flash('Book deleted.')
    return redirect(url_for('admin_books'))


# ---------------- admin: shopping cart ----------------
@app.get('/admin/cart')
@admin_required
def admin_cart():
    data = query_all("SELECT * FROM shopping_cart")
    return render_template('index3.html', cart_items=data, title="Shopping Cart Data")


@app.get('/admin/cart/add')
@admin_required
def admin_cart_form():
    return render_template('add_item.html', title="Add Items")


@app.post('/admin/cart/add')
@admin_required
def admin_cart_add():
    user_id = request.form.get('user_ID')
    isbn = request.form.get('isbn')
    qty = int(request.form.get('quantity') or 1)
    existing = query_one("SELECT quantity FROM shopping_cart WHERE user_ID=%s AND isbn=%s",
                         (user_id, isbn))
    if existing:
        execute("UPDATE shopping_cart SET quantity=%s WHERE user_ID=%s AND isbn=%s",
                (existing['quantity'] + qty, user_id, isbn))
    else:
        execute("INSERT INTO shopping_cart (user_ID, isbn, quantity) VALUES (%s, %s, %s)",
                (user_id, isbn, qty))
    flash(f'Item added to cart for {user_id}.')
    return redirect(url_for('admin_cart'))


@app.post('/admin/cart/update')
@admin_required
def admin_cart_update():
    execute("UPDATE shopping_cart SET quantity=%s WHERE user_ID=%s AND isbn=%s",
            (int(request.form['quantity']), request.form['user_ID'], request.form['isbn']))
    flash(f"Cart item {request.form['isbn']} updated.")
    return redirect(url_for('admin_cart'))


@app.get('/admin/cart/delete/<un>/<isbn>')
@admin_required
def admin_cart_delete(un, isbn):
    execute("DELETE FROM shopping_cart WHERE isbn=%s AND user_ID=%s", (isbn, un))
    flash('Cart item removed.')
    return redirect(url_for('admin_cart'))


# ---------------- admin: orders ----------------
@app.get('/admin/orders')
@admin_required
def admin_orders():
    data = query_all("SELECT * FROM orders")
    return render_template('index4.html', orders=data, title="Orders Data")


@app.get('/admin/orders/add')
@admin_required
def admin_order_form():
    return render_template('add_order.html', title="Add Orders")


@app.post('/admin/orders/add')
@admin_required
def admin_order_add():
    order_id = next_order_id()
    execute(
        "INSERT INTO orders (order_ID, user_ID, order_date, order_status, total_amount) "
        "VALUES (%s, %s, %s, %s, %s)",
        (order_id, request.form.get('user_ID'), request.form.get('order_date'),
         request.form.get('order_status'), request.form.get('total_amount') or 0),
    )
    flash(f"Order created for user {request.form.get('user_ID')}.")
    return redirect(url_for('admin_orders'))


@app.post('/admin/orders/update')
@admin_required
def admin_order_update():
    execute("UPDATE orders SET order_status=%s, total_amount=%s WHERE order_ID=%s",
            (request.form['order_status'], request.form['total_amount'], request.form['order_ID']))
    flash(f"Order {request.form['order_ID']} updated.")
    return redirect(url_for('admin_orders'))


@app.get('/admin/orders/delete/<order_id>')
@admin_required
def admin_order_delete(order_id):
    execute("DELETE FROM orders WHERE order_ID=%s", (order_id,))
    flash('Order deleted.')
    return redirect(url_for('admin_orders'))


# ---------------- admin: order items ----------------
@app.get('/admin/order_items')
@admin_required
def admin_order_items():
    data = query_all("SELECT * FROM order_items")
    return render_template('index5.html', order_items=data, title="Order Items Data")


@app.get('/admin/order_items/add')
@admin_required
def admin_order_item_form():
    return render_template('add_order_item.html', title="Add Order Item")


@app.post('/admin/order_items/add')
@admin_required
def admin_order_item_add():
    execute("INSERT INTO order_items (order_ID, isbn, quantity, price) VALUES (%s, %s, %s, %s)",
            (request.form.get('order_ID'), request.form.get('isbn'),
             int(request.form.get('quantity') or 0), float(request.form.get('price') or 0)))
    flash(f"Item {request.form.get('isbn')} added to order {request.form.get('order_ID')}.")
    return redirect(url_for('admin_order_items'))


@app.post('/admin/order_items/update')
@admin_required
def admin_order_item_update():
    execute("UPDATE order_items SET quantity=%s, price=%s WHERE order_ID=%s AND isbn=%s",
            (int(request.form['quantity']), float(request.form['price']),
             request.form['order_ID'], request.form['isbn']))
    flash(f"Item {request.form['isbn']} in order {request.form['order_ID']} updated.")
    return redirect(url_for('admin_order_items'))


@app.get('/admin/order_items/delete/<order_id>/<isbn>')
@admin_required
def admin_order_item_delete(order_id, isbn):
    execute("DELETE FROM order_items WHERE order_ID=%s AND isbn=%s", (order_id, isbn))
    flash(f'Item {isbn} removed from order {order_id}.')
    return redirect(url_for('admin_order_items'))


if __name__ == '__main__':
    # Local dev only. In production a WSGI server imports `app` instead.
    app.run(debug=os.environ.get('FLASK_DEBUG', '1') == '1')
