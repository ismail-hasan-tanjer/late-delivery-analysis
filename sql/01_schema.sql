-- Nine tables, typed and linked. Run first; it rebuilds the schema from scratch.
DROP SCHEMA IF EXISTS olist CASCADE;
CREATE SCHEMA olist;
SET search_path = olist;

CREATE TABLE customers (
    customer_id         char(32) PRIMARY KEY,   -- one per order
    customer_unique_id  char(32) NOT NULL,      -- one per person
    zip_prefix          char(5)  NOT NULL,
    city                text     NOT NULL,
    state               char(2)  NOT NULL
);

CREATE TABLE sellers (
    seller_id   char(32) PRIMARY KEY,
    zip_prefix  char(5)  NOT NULL,
    city        text     NOT NULL,
    state       char(2)  NOT NULL
);

CREATE TABLE products (
    product_id          char(32) PRIMARY KEY,
    category            text,
    name_length         numeric,
    description_length  numeric,
    photos              numeric,
    weight_g            numeric,
    length_cm           numeric,
    height_cm           numeric,
    width_cm            numeric
);

-- No foreign key from products: two categories have no translation in the source.
CREATE TABLE category_translation (
    category          text PRIMARY KEY,
    category_english  text NOT NULL
);

CREATE TABLE orders (
    order_id        char(32) PRIMARY KEY,
    customer_id     char(32) NOT NULL REFERENCES customers,
    status          text      NOT NULL,
    purchased_at    timestamp NOT NULL,
    approved_at     timestamp,
    shipped_at      timestamp,
    delivered_at    timestamp,
    promised_date   timestamp NOT NULL          -- always midnight: it is a day, not a moment
);

CREATE TABLE order_items (
    order_id        char(32) NOT NULL REFERENCES orders,
    item_no         int      NOT NULL,
    product_id      char(32) NOT NULL REFERENCES products,
    seller_id       char(32) NOT NULL REFERENCES sellers,
    ship_limit_at   timestamp NOT NULL,
    price           numeric(10,2) NOT NULL,
    freight         numeric(10,2) NOT NULL,
    PRIMARY KEY (order_id, item_no)
);

CREATE TABLE payments (
    order_id      char(32) NOT NULL REFERENCES orders,
    payment_no    int      NOT NULL,
    type          text     NOT NULL,
    installments  int      NOT NULL,
    value         numeric(10,2) NOT NULL,
    PRIMARY KEY (order_id, payment_no)
);

-- review_id repeats in the source, so the key is the pair.
CREATE TABLE reviews (
    review_id    char(32) NOT NULL,
    order_id     char(32) NOT NULL REFERENCES orders,
    score        int      NOT NULL CHECK (score BETWEEN 1 AND 5),
    title        text,
    message      text,
    created_at   timestamp NOT NULL,
    answered_at  timestamp NOT NULL,
    PRIMARY KEY (review_id, order_id)
);

CREATE TABLE geolocation (
    zip_prefix  char(5) NOT NULL,
    lat         double precision NOT NULL,
    lng         double precision NOT NULL,
    city        text,
    state       char(2)
);