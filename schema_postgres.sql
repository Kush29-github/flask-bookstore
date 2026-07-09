-- ============================================================
--  Bookstore — PostgreSQL schema + data (for Neon / Supabase / any Postgres)
--
--  Load into your Neon database, e.g. from the Neon SQL Editor (paste this),
--  or with psql:
--     psql "postgresql://USER:PASS@HOST/DB?sslmode=require" -f schema_postgres.sql
--
--  Seed users are demo accounts. Every seed login uses password: demo1234
--     demo1@example.com / demo1234   (any seeded user, same password)
-- ============================================================

DROP TABLE IF EXISTS order_items;
DROP TABLE IF EXISTS shopping_cart;
DROP TABLE IF EXISTS orders;
DROP TABLE IF EXISTS books;
DROP TABLE IF EXISTS users;

CREATE TABLE users (
    user_id          varchar(20)  PRIMARY KEY,
    name             varchar(20)  NOT NULL,
    email            varchar(50)  NOT NULL,
    phone            varchar(20),
    shipping_address text,
    password         varchar(255) NOT NULL,
    last_login       timestamp
);

CREATE TABLE books (
    isbn             varchar(255) PRIMARY KEY,
    title            varchar(255) NOT NULL,
    publisher        varchar(255) NOT NULL,
    publication_year int,
    genre            varchar(50),
    language         varchar(50),
    price            numeric(8,2) CHECK (price >= 0),
    stock_quantity   int          CHECK (stock_quantity >= 0)
);

CREATE TABLE orders (
    order_id     varchar(255) PRIMARY KEY,
    user_id      varchar(20)  REFERENCES users(user_id) ON DELETE RESTRICT,
    order_date   date,
    order_status varchar(50),
    total_amount numeric(10,2)
);

CREATE TABLE order_items (
    order_id varchar(255) REFERENCES orders(order_id) ON DELETE CASCADE,
    isbn     varchar(255) REFERENCES books(isbn)      ON DELETE RESTRICT,
    quantity int,
    price    numeric(8,2) NOT NULL,
    PRIMARY KEY (order_id, isbn)
);

CREATE TABLE shopping_cart (
    user_id  varchar(20)  REFERENCES users(user_id) ON DELETE RESTRICT,
    isbn     varchar(255) REFERENCES books(isbn)     ON DELETE RESTRICT,
    quantity int CHECK (quantity >= 0),
    PRIMARY KEY (user_id, isbn)
);

-- ---------- data ----------

INSERT INTO users (user_id, name, email, phone, shipping_address, password, last_login) VALUES
('demo1', 'Demo User 1', 'demo1@example.com', '0000000000', '123 Demo Street, Demo City', 'scrypt:32768:8:1$xLErlzNUzfafPp6Y$3d3c2b47c4fdaf37fc84479b5fa24afbb371baed01c4aa96d3b7181dfe6949db9f525b3d2c8fe6416ccd132543ba318ddd0f4f1a76a2c7b08c82670d2711b765', '2025-09-25 09:12:34'),
('demo2', 'Demo User 2', 'demo2@example.com', '0000000000', '123 Demo Street, Demo City', 'scrypt:32768:8:1$xLErlzNUzfafPp6Y$3d3c2b47c4fdaf37fc84479b5fa24afbb371baed01c4aa96d3b7181dfe6949db9f525b3d2c8fe6416ccd132543ba318ddd0f4f1a76a2c7b08c82670d2711b765', '2025-09-22 13:50:00'),
('demo3', 'Demo User 3', 'demo3@example.com', '0000000000', '123 Demo Street, Demo City', 'scrypt:32768:8:1$xLErlzNUzfafPp6Y$3d3c2b47c4fdaf37fc84479b5fa24afbb371baed01c4aa96d3b7181dfe6949db9f525b3d2c8fe6416ccd132543ba318ddd0f4f1a76a2c7b08c82670d2711b765', '2025-09-24 18:45:00'),
('demo4', 'Demo User 4', 'demo4@example.com', '0000000000', '123 Demo Street, Demo City', 'scrypt:32768:8:1$xLErlzNUzfafPp6Y$3d3c2b47c4fdaf37fc84479b5fa24afbb371baed01c4aa96d3b7181dfe6949db9f525b3d2c8fe6416ccd132543ba318ddd0f4f1a76a2c7b08c82670d2711b765', '2025-09-20 07:22:00'),
('demo5', 'Demo User 5', 'demo5@example.com', '0000000000', '123 Demo Street, Demo City', 'scrypt:32768:8:1$xLErlzNUzfafPp6Y$3d3c2b47c4fdaf37fc84479b5fa24afbb371baed01c4aa96d3b7181dfe6949db9f525b3d2c8fe6416ccd132543ba318ddd0f4f1a76a2c7b08c82670d2711b765', '2025-09-18 21:10:00'),
('demo6', 'Demo User 6', 'demo6@example.com', '0000000000', '123 Demo Street, Demo City', 'scrypt:32768:8:1$xLErlzNUzfafPp6Y$3d3c2b47c4fdaf37fc84479b5fa24afbb371baed01c4aa96d3b7181dfe6949db9f525b3d2c8fe6416ccd132543ba318ddd0f4f1a76a2c7b08c82670d2711b765', '2025-09-10 11:05:00'),
('demo7', 'Demo User 7', 'demo7@example.com', '0000000000', '123 Demo Street, Demo City', 'scrypt:32768:8:1$xLErlzNUzfafPp6Y$3d3c2b47c4fdaf37fc84479b5fa24afbb371baed01c4aa96d3b7181dfe6949db9f525b3d2c8fe6416ccd132543ba318ddd0f4f1a76a2c7b08c82670d2711b765', '2025-09-26 08:03:00'),
('demo8', 'Demo User 8', 'demo8@example.com', '0000000000', '123 Demo Street, Demo City', 'scrypt:32768:8:1$xLErlzNUzfafPp6Y$3d3c2b47c4fdaf37fc84479b5fa24afbb371baed01c4aa96d3b7181dfe6949db9f525b3d2c8fe6416ccd132543ba318ddd0f4f1a76a2c7b08c82670d2711b765', '2025-09-25 02:30:00');

INSERT INTO books (isbn, title, publisher, publication_year, genre, language, price, stock_quantity) VALUES
('978-0131103627','The C Programming Language','Prentice Hall',1988,'Programming','English',550.00,20),
('978-0140449136','The Odyssey','Penguin Classics',2003,'Classic','English',300.00,30),
('978-0553382563','Angels and Demons','Pocket Books',2003,'Thriller','English',400.00,25),
('978-0596009205','Head First Java','OReilly Media',2005,'Programming','English',750.00,15),
('978-8172234980','The Alchemist','HarperCollins',1993,'Fiction','English',300.00,40);

-- (user ids normalised to lowercase to satisfy Postgres case-sensitive foreign keys)
INSERT INTO orders (order_id, user_id, order_date, order_status, total_amount) VALUES
('101','demo1','2025-09-20','pending',550.00),
('102','demo3','2025-09-22','Pending',1500.00),
('103','demo7','2025-09-24','Shipped',300.00),
('104','demo5','2025-09-25','Completed',1200.00),
('105','demo8','2025-09-26','Cancelled',250.00);

INSERT INTO order_items (order_id, isbn, quantity, price) VALUES
('101','978-0131103627',1,550.00),
('102','978-0596009205',2,750.00),
('103','978-8172234980',1,300.00),
('104','978-0553382563',3,400.00),
('105','978-0140449136',1,250.00);

INSERT INTO shopping_cart (user_id, isbn, quantity) VALUES
('demo1','978-0131103627',1),
('demo3','978-0131103627',1),
('demo3','978-0596009205',2),
('demo5','978-0553382563',3),
('demo7','978-8172234980',1);
