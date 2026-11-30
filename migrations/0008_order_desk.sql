CREATE TABLE shop_order_quotes (
 order_id TEXT PRIMARY KEY REFERENCES orders(id),
 sales_mode TEXT NOT NULL CHECK(sales_mode IN ('preview','live')),
 promo_type TEXT NOT NULL, promo_value INTEGER NOT NULL, promo_min_rub INTEGER NOT NULL,
 bonus_percent INTEGER NOT NULL, original_points INTEGER NOT NULL
);
CREATE TABLE shop_order_calculations (
 order_id TEXT NOT NULL REFERENCES shop_order_quotes(order_id), revision INTEGER NOT NULL,
 items_json TEXT NOT NULL, subtotal_minor BIGINT NOT NULL CHECK(subtotal_minor>=0),
 discount_minor BIGINT NOT NULL CHECK(discount_minor>=0), points_rub INTEGER NOT NULL CHECK(points_rub>=0),
 delivery_minor BIGINT NOT NULL CHECK(delivery_minor>=0), total_minor BIGINT NOT NULL CHECK(total_minor>=0),
 reason TEXT NOT NULL, created_at TEXT NOT NULL, PRIMARY KEY(order_id,revision)
);
CREATE TABLE shop_order_invoices (
 order_id TEXT PRIMARY KEY REFERENCES shop_order_quotes(order_id), revision INTEGER NOT NULL,
 total_minor BIGINT NOT NULL CHECK(total_minor>=0), accepted_by TEXT NOT NULL,
 accepted_at TEXT NOT NULL,
 FOREIGN KEY(order_id,revision) REFERENCES shop_order_calculations(order_id,revision)
);
CREATE TABLE shop_order_settlements (
 order_id TEXT NOT NULL REFERENCES shop_order_invoices(order_id), kind TEXT NOT NULL CHECK(kind IN ('receipt','refund')),
 method TEXT NOT NULL, amount_minor BIGINT NOT NULL CHECK(amount_minor>=0),
 reference TEXT NOT NULL, actor TEXT NOT NULL, created_at TEXT NOT NULL,
 PRIMARY KEY(order_id,kind), UNIQUE(method,reference)
);
CREATE TABLE shop_order_thread (
 id TEXT PRIMARY KEY, order_id TEXT NOT NULL REFERENCES shop_order_details(order_id),
 sender TEXT NOT NULL CHECK(sender IN ('staff','customer')), ciphertext TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE INDEX shop_thread_order ON shop_order_thread(order_id,created_at,id);
CREATE TABLE shop_order_receipts (
 id TEXT PRIMARY KEY, order_id TEXT NOT NULL REFERENCES shop_order_invoices(order_id),
 ciphertext TEXT NOT NULL, mime_type TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE INDEX shop_receipts_order ON shop_order_receipts(order_id,created_at,id);
