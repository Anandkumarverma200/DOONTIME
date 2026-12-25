-- Additive migration for server-side bearer-token revocation.
-- Select the intended database explicitly before running this migration.
-- This migration does not modify or delete existing rows.

CREATE TABLE IF NOT EXISTS revoked_tokens (
  token_id CHAR(64) NOT NULL PRIMARY KEY,
  user_id CHAR(36) NOT NULL,
  revoked_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  expires_at DATETIME(3) NOT NULL,
  INDEX idx_revoked_tokens_expires_at (expires_at)
) ENGINE=InnoDB;
