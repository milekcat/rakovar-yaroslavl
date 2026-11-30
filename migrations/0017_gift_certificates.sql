CREATE TABLE shop_gift_purchases (
 id TEXT PRIMARY KEY, buyer_id TEXT NOT NULL REFERENCES visitors(guest_id),
 sales_mode TEXT NOT NULL CHECK(sales_mode IN ('preview','live')),
 amount_minor BIGINT NOT NULL CHECK(amount_minor>0),
 state TEXT NOT NULL CHECK(state IN ('pending','issued','cancelled')),
 details TEXT NOT NULL, created_at TEXT NOT NULL, paid_at TEXT,
 payment_method TEXT, payment_reference TEXT,
 UNIQUE(payment_method,payment_reference)
);
CREATE INDEX gift_purchase_buyer ON shop_gift_purchases(buyer_id,sales_mode,created_at);
CREATE TABLE shop_gift_cards (
 id TEXT PRIMARY KEY, purchase_id TEXT UNIQUE REFERENCES shop_gift_purchases(id),
 sales_mode TEXT NOT NULL CHECK(sales_mode IN ('preview','live')),
 code_digest TEXT NOT NULL UNIQUE, code_ciphertext TEXT NOT NULL,
 owner_id TEXT REFERENCES visitors(guest_id),
 initial_minor BIGINT NOT NULL CHECK(initial_minor>0),
 remaining_minor BIGINT NOT NULL CHECK(remaining_minor>=0 AND remaining_minor<=initial_minor),
 issued_at TEXT NOT NULL, expires_at TEXT
);
CREATE INDEX gift_cards_wallet ON shop_gift_cards(owner_id,sales_mode,expires_at,issued_at);
CREATE TABLE shop_gift_allocations (
 order_id TEXT NOT NULL REFERENCES shop_order_invoices(order_id),
 card_id TEXT NOT NULL REFERENCES shop_gift_cards(id),
 amount_minor BIGINT NOT NULL CHECK(amount_minor>0), returned_at TEXT,
 PRIMARY KEY(order_id,card_id)
);
CREATE TABLE shop_gift_ledger (
 reference TEXT PRIMARY KEY, owner_id TEXT NOT NULL REFERENCES visitors(guest_id),
 sales_mode TEXT NOT NULL CHECK(sales_mode IN ('preview','live')),
 card_id TEXT NOT NULL REFERENCES shop_gift_cards(id), order_id TEXT REFERENCES orders(id),
 delta_minor BIGINT NOT NULL CHECK(delta_minor<>0),
 reason TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE INDEX gift_ledger_owner ON shop_gift_ledger(owner_id,sales_mode,created_at);
