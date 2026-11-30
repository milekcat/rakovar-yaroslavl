CREATE TABLE shop_test_payment (
 order_id TEXT PRIMARY KEY REFERENCES shop_order_invoices(order_id),
 request_key TEXT NOT NULL UNIQUE, external_id TEXT UNIQUE, checkout_url TEXT,
 phase TEXT NOT NULL CHECK(phase IN ('creating','pending','succeeded','canceled')),
 created_at_epoch BIGINT NOT NULL
);
