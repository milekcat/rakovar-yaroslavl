CREATE TABLE shop_max_link (
 subject TEXT PRIMARY KEY, guest_id TEXT NOT NULL UNIQUE REFERENCES shop_accounts(guest_id), linked_at TEXT NOT NULL
);
CREATE TABLE shop_max_launch (
 digest TEXT PRIMARY KEY, nonce TEXT NOT NULL, expires_at BIGINT NOT NULL
);
CREATE INDEX shop_max_launch_expiration ON shop_max_launch(expires_at);
