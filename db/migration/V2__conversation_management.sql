ALTER TABLE assistant_conversations
 ADD COLUMN pinned BOOLEAN NOT NULL DEFAULT FALSE,
 ADD COLUMN favorite BOOLEAN NOT NULL DEFAULT FALSE,
 ADD COLUMN pinned_at DATETIME(6) NULL,
 ADD INDEX idx_conversation_order(owner,pinned,pinned_at,updated_at);
