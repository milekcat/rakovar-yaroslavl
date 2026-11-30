CREATE TABLE shop_delivery_tasks (
 order_id TEXT PRIMARY KEY REFERENCES shop_order_invoices(order_id),
 staff_id TEXT NOT NULL REFERENCES staff_accounts(id), status TEXT NOT NULL
 CHECK(status IN ('assigned','accepted','en_route','arrived','delivered','closed')),
 revision INTEGER NOT NULL DEFAULT 1, proof TEXT NOT NULL, attempts INTEGER NOT NULL DEFAULT 0 CHECK(attempts>=0),
 updated_at TEXT NOT NULL
);
CREATE INDEX shop_delivery_my_tasks ON shop_delivery_tasks(staff_id,status);
CREATE TABLE shop_delivery_events (
 id TEXT PRIMARY KEY, order_id TEXT NOT NULL REFERENCES shop_delivery_tasks(order_id),
 transition TEXT NOT NULL, actor TEXT NOT NULL, at TEXT NOT NULL
);
CREATE INDEX shop_delivery_history ON shop_delivery_events(order_id,at);
CREATE TABLE shop_delivery_location (
 order_id TEXT PRIMARY KEY REFERENCES shop_delivery_tasks(order_id), seq INTEGER NOT NULL,
 latitude DOUBLE PRECISION NOT NULL, longitude DOUBLE PRECISION NOT NULL,
 accuracy_m DOUBLE PRECISION NOT NULL, captured_at BIGINT NOT NULL
);
