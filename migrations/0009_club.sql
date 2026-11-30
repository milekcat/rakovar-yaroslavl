CREATE TABLE club_purchase_policy (
 order_id TEXT PRIMARY KEY REFERENCES shop_order_quotes(order_id),
 active INTEGER NOT NULL CHECK(active IN (0,1)), rule_version INTEGER NOT NULL,
 rate INTEGER NOT NULL CHECK(rate>=0), first_bonus INTEGER NOT NULL CHECK(first_bonus>=0)
);
CREATE TABLE club_wallet (
 guest_id TEXT NOT NULL REFERENCES visitors(guest_id), sales_mode TEXT NOT NULL CHECK(sales_mode IN ('preview','live')),
 balance BIGINT NOT NULL DEFAULT 0 CHECK(balance>=0), debt BIGINT NOT NULL DEFAULT 0 CHECK(debt>=0),
 PRIMARY KEY(guest_id,sales_mode)
);
CREATE TABLE club_purchase (
 order_id TEXT PRIMARY KEY REFERENCES shop_order_quotes(order_id), guest_id TEXT NOT NULL REFERENCES visitors(guest_id),
 sales_mode TEXT NOT NULL CHECK(sales_mode IN ('preview','live')), net_minor BIGINT NOT NULL CHECK(net_minor>0),
 earned BIGINT NOT NULL CHECK(earned>=0), first_grant INTEGER NOT NULL CHECK(first_grant IN (0,1)),
 rule_version INTEGER NOT NULL, completed_at TEXT NOT NULL, reversed_at TEXT
);
CREATE UNIQUE INDEX first_club_purchase ON club_purchase(guest_id,sales_mode) WHERE first_grant=1;
CREATE INDEX club_purchase_window ON club_purchase(guest_id,sales_mode,completed_at);
CREATE TABLE club_wallet_entries (
 source TEXT PRIMARY KEY, guest_id TEXT NOT NULL, sales_mode TEXT NOT NULL,
 balance_delta BIGINT NOT NULL, debt_delta BIGINT NOT NULL, reason TEXT NOT NULL,
 created_at TEXT NOT NULL, FOREIGN KEY(guest_id,sales_mode) REFERENCES club_wallet(guest_id,sales_mode)
);
CREATE INDEX club_wallet_history ON club_wallet_entries(guest_id,sales_mode,created_at);
CREATE TABLE club_reward_campaigns (
 id TEXT PRIMARY KEY, title TEXT NOT NULL, rules TEXT NOT NULL,
 sales_mode TEXT NOT NULL CHECK(sales_mode IN ('preview','live')),
 fund TEXT NOT NULL CHECK(fund IN ('purchases','games','partner')),
 enabled INTEGER NOT NULL DEFAULT 1 CHECK(enabled IN (0,1)), starts_at TEXT NOT NULL, ends_at TEXT NOT NULL,
 period_days INTEGER NOT NULL CHECK(period_days BETWEEN 1 AND 365),
 min_orders INTEGER NOT NULL CHECK(min_orders>=1), min_net_minor BIGINT NOT NULL CHECK(min_net_minor>=0),
 per_user INTEGER NOT NULL CHECK(per_user>=1), price INTEGER NOT NULL CHECK(price>=0),
 unit_cost_minor BIGINT NOT NULL CHECK(unit_cost_minor>=0), unit_value_minor BIGINT NOT NULL CHECK(unit_value_minor>0),
 cost_cap_minor BIGINT NOT NULL CHECK(cost_cap_minor>=0), face_cap_minor BIGINT NOT NULL CHECK(face_cap_minor>0),
 created_at TEXT NOT NULL
);
CREATE TABLE club_reward_codes (
 id TEXT PRIMARY KEY, campaign_id TEXT NOT NULL REFERENCES club_reward_campaigns(id), fingerprint TEXT NOT NULL UNIQUE,
 ciphertext TEXT NOT NULL
);
CREATE INDEX club_reward_pool ON club_reward_codes(campaign_id);
CREATE TABLE club_reward_claims (
 id TEXT PRIMARY KEY, campaign_id TEXT NOT NULL REFERENCES club_reward_campaigns(id),
 guest_id TEXT NOT NULL REFERENCES visitors(guest_id), code_id TEXT UNIQUE REFERENCES club_reward_codes(id),
 state TEXT NOT NULL CHECK(state IN ('reserved','issued','cancelled')), created_at TEXT NOT NULL
);
CREATE INDEX club_reward_claims_campaign ON club_reward_claims(campaign_id,state,guest_id);
CREATE TABLE club_reward_history (
 claim_id TEXT NOT NULL REFERENCES club_reward_claims(id), state TEXT NOT NULL, created_at TEXT NOT NULL,
 PRIMARY KEY(claim_id,state)
);
