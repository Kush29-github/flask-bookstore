# The Bookstore

A Flask + PostgreSQL bookstore with a **customer storefront** (browse → cart → checkout)
and a password-protected **admin panel** for managing the store.

The whole app is server-rendered with Jinja2 templates and a shared stylesheet — no
build step, no JavaScript framework.

---

## Tech stack

| Layer     | Choice                                              |
|-----------|-----------------------------------------------------|
| Backend   | Flask (single file, `user.py`)                      |
| Database  | PostgreSQL (`psycopg2`)                             |
| Templates | Jinja2 with a shared `base.html` + partials         |
| Styling   | One external stylesheet (`static/style.css`), warm theme |
| Auth      | Flask session; hashed passwords (`werkzeug`)        |
| Fonts/Icons | Fraunces + Inter (Google Fonts) + Font Awesome 6  |

> Runs locally against Postgres too: set `DATABASE_URL` (or the `PG*` vars) and
> `python user.py`. The MySQL files (`schema.sql`, `schema_tables.sql`) are kept only
> as a record of the original database.

---

## Project layout

```
bookstore/
├── user.py            # Flask app: all routes (storefront + auth + admin)
├── schema.sql         # MySQL schema + seed data (books + demo customer)
├── requirements.txt   # Python dependencies
├── README.md
└── templates/
    ├── store_home.html      store_book.html     store_cart.html
    ├── store_checkout.html  store_login.html    store_register.html
    ├── admin_home.html      admin_login.html
    ├── index.html   index2.html  index3.html  index4.html  index5.html   (admin lists)
    └── add_user.html  add_book.html  add_item.html  add_order.html  add_order_item.html
```

---

## Setup & run

### 1. Install dependencies
```bash
pip install -r requirements.txt
```

### 2. Create the database
Make sure MySQL is running, then load the schema. `schema.sql` is an exact dump of
the five bookstore tables (`users`, `books`, `orders`, `order_items`,
`shopping_cart`) with all their data. It runs `CREATE DATABASE IF NOT EXISTS mydb1`
and `DROP TABLE` for **only those five tables** — any other tables already in
`mydb1` are left untouched.
```bash
mysql -u root -p < schema.sql
```
> If you already have the working `mydb1` with this data, you can skip this step.

### 3. Configure credentials
Config is read from environment variables (with local-dev defaults). For local use
you can either rely on the defaults in `user.py` or copy `.env.example` to `.env`
and edit it:
```bash
cp .env.example .env      # then edit DB_PASSWORD, SECRET_KEY, ADMIN_PASSWORD, ...
```
Recognised variables: `DB_HOST`, `DB_USER`, `DB_PASSWORD`, `DB_NAME`, `DB_PORT`,
`SECRET_KEY`, `ADMIN_USERNAME`, `ADMIN_PASSWORD`, `FLASK_DEBUG`.

### 4. Run
```bash
python user.py
```
Visit **http://127.0.0.1:5000/**

- **Storefront:** `/`
- **Admin panel:** `/admin`  (redirects to `/admin/login`)

### Accounts
- **Customer (from seed data):** `demo1@example.com` / `demo1234`
  (any seeded user works — `demo1@example.com` … `demo8@example.com`, all password `demo1234`)
- **Admin:** set via `ADMIN_USERNAME` / `ADMIN_PASSWORD` in your environment (see `.env.example`)

---

## How it fits together

- A customer registers/logs in, browses the catalog, and adds books to their cart.
- The cart is stored in the `shopping_cart` table (one row per user+book), so a
  logged-in customer's cart survives across sessions **and** shows up in the admin
  *Cart Management* screen.
- At checkout an `orders` row + `order_items` rows are created, book `stock_quantity`
  is decremented, and the cart is cleared.
- Admins manage everything (books, users, carts, orders, order items) from `/admin`.

---

## Routes / API reference

### Storefront (customer)
| Method | Path              | Purpose                                        |
|--------|-------------------|------------------------------------------------|
| GET    | `/`               | Catalog. Query params: `q` (search), `genre`   |
| GET    | `/book/<isbn>`    | Book detail page                               |
| POST   | `/cart/add`       | Add to cart (`isbn`, `quantity`) — login req.  |
| GET    | `/cart`           | View cart — login required                     |
| POST   | `/cart/update`    | Update line quantity (`isbn`, `quantity`)      |
| POST   | `/cart/remove`    | Remove line (`isbn`)                            |
| GET    | `/checkout`       | Checkout summary + shipping form               |
| POST   | `/checkout`       | Place order (`shipping_address`)               |

### Auth
| Method | Path         | Purpose                                  |
|--------|--------------|------------------------------------------|
| GET/POST | `/register` | Customer sign-up (`name,email,password,phone,shipping_address`) |
| GET/POST | `/login`    | Customer login (`email,password`)        |
| GET    | `/logout`     | Customer logout                          |
| GET/POST | `/admin/login` | Admin login (`username,password`)     |
| GET    | `/admin/logout` | Admin logout                           |

### Admin (all require an admin session)
| Method | Path                                         | Purpose                 |
|--------|----------------------------------------------|-------------------------|
| GET    | `/admin`                                     | Dashboard + stats       |
| GET    | `/admin/users`                               | List users              |
| GET/POST | `/admin/users/add`                         | Add user                |
| POST   | `/admin/users/update`                        | Update user             |
| GET    | `/admin/users/delete/<user_id>`              | Delete user             |
| GET    | `/admin/books`                               | List books              |
| GET/POST | `/admin/books/add`                         | Add book                |
| POST   | `/admin/books/update`                        | Update book             |
| GET    | `/admin/books/delete/<isbn>`                 | Delete book             |
| GET    | `/admin/cart`                                | List cart rows          |
| GET/POST | `/admin/cart/add`                          | Add cart row            |
| POST   | `/admin/cart/update`                         | Update cart row         |
| GET    | `/admin/cart/delete/<user_id>/<isbn>`        | Delete cart row         |
| GET    | `/admin/orders`                              | List orders             |
| GET/POST | `/admin/orders/add`                        | Add order               |
| POST   | `/admin/orders/update`                       | Update order            |
| GET    | `/admin/orders/delete/<order_id>`            | Delete order            |
| GET    | `/admin/order_items`                         | List order items        |
| GET/POST | `/admin/order_items/add`                   | Add order item          |
| POST   | `/admin/order_items/update`                  | Update order item       |
| GET    | `/admin/order_items/delete/<order_id>/<isbn>`| Delete order item       |

---

---

## Deploying free: Neon (Postgres) + Render (app)

Three free accounts, no credit card: **Neon** for the database, **GitHub** for the
code, **Render** for the app.

**1. Database — Neon**
- Sign up at [neon.tech](https://neon.tech) → create a project (this makes a Postgres DB).
- Open the project's **SQL Editor**, paste the entire contents of
  [`schema_postgres.sql`](schema_postgres.sql), and run it. That creates the tables and
  seed data (passwords already hashed).
- Copy the project's **connection string** — it looks like
  `postgresql://user:pass@ep-xxx.aws.neon.tech/dbname?sslmode=require`. This is your
  `DATABASE_URL`.

**2. Code — GitHub**
- Put this folder in a GitHub repo (public or private):
  ```bash
  git init && git add . && git commit -m "Bookstore"
  git branch -M main
  git remote add origin https://github.com/YOURNAME/bookstore.git
  git push -u origin main
  ```

**3. App — Render**
- Sign up at [render.com](https://render.com) → **New → Web Service** → connect your repo.
- Settings:
  - **Build command:** `pip install -r requirements.txt`
  - **Start command:** `gunicorn user:app --bind 0.0.0.0:$PORT`
  - **Instance type:** Free
- Add **Environment Variables**:
  | Key | Value |
  |-----|-------|
  | `DATABASE_URL` | the Neon connection string from step 1 |
  | `SECRET_KEY` | a long random string |
  | `ADMIN_USERNAME` | `admin` |
  | `ADMIN_PASSWORD` | a strong password of your choice |
  | `FLASK_DEBUG` | `0` |
- Click **Create Web Service**. When the build finishes you get a public URL like
  `https://bookstore-xxxx.onrender.com` (admin at `/admin`).

> The free Render instance sleeps after ~15 min idle; the first hit afterward takes
> ~30–60 s to wake, then it's fast.

**Test the DB locally first (optional but recommended).** With `psycopg2-binary`
installed, put your Neon `DATABASE_URL` in a `.env` file and run `python user.py`, then
open `http://127.0.0.1:5000` — if it works locally against Neon, it'll work on Render.

---

## Notes

- **Passwords are hashed** with `werkzeug.security`. The `users.password` column is
  `varchar(255)`. Any legacy plaintext row is upgraded to a hash the first time that
  user logs in; the seed data in `schema_postgres.sql` is already hashed.
- Config comes from environment variables; `debug` is off unless `FLASK_DEBUG=1`.
- The DB connection is opened per-request and closed after (safe under multi-worker
  production servers).
- `user_id` is a short human string (`kush.msc`); customer sign-ups auto-derive one
  from the email. `order_ID` is a sequential number continuing from the existing data.
- All SQL uses parameterised queries (no string interpolation).
- Further hardening for real use: move admin accounts into the DB with roles, add
  CSRF protection, and serve behind HTTPS (PythonAnywhere already provides HTTPS).
