CREATE TABLE erp_mail_drafts (
 id TEXT PRIMARY KEY, mailbox TEXT NOT NULL, revision INTEGER NOT NULL CHECK(revision>0),
 state TEXT NOT NULL CHECK(state IN ('draft','sending','accepted','uncertain')),
 ciphertext TEXT NOT NULL, message_id TEXT NOT NULL DEFAULT '',
 copy_status TEXT NOT NULL DEFAULT '', created_by TEXT NOT NULL, updated_at TEXT NOT NULL,
 started_epoch BIGINT NOT NULL DEFAULT 0
);
CREATE INDEX erp_mail_mailbox ON erp_mail_drafts(mailbox,updated_at);
