-- FindIt MySQL schema (generated from app/models.py).
-- Optional: the app can also create these tables itself with `flask --app run.py init-db`.
-- Run AFTER create_database.sql.
USE findit;

CREATE TABLE users (
  id INTEGER NOT NULL AUTO_INCREMENT,
  name VARCHAR(90) NOT NULL,
  email VARCHAR(254) NOT NULL,
  password_hash VARCHAR(255) NOT NULL,
  is_verified BOOL NOT NULL,
  is_admin BOOL NOT NULL,
  created_at DATETIME NOT NULL,
  PRIMARY KEY (id)
);

CREATE UNIQUE INDEX ix_users_email ON users (email);

CREATE TABLE notifications (
  id INTEGER NOT NULL AUTO_INCREMENT,
  user_id INTEGER NOT NULL,
  title VARCHAR(140) NOT NULL,
  body VARCHAR(300) NOT NULL,
  link VARCHAR(300),
  is_read BOOL NOT NULL,
  created_at DATETIME NOT NULL,
  PRIMARY KEY (id),
  FOREIGN KEY(user_id) REFERENCES users (id)
);

CREATE INDEX ix_notifications_user_id ON notifications (user_id);

CREATE TABLE reports (
  id INTEGER NOT NULL AUTO_INCREMENT,
  author_id INTEGER NOT NULL,
  kind VARCHAR(8) NOT NULL,
  title VARCHAR(120) NOT NULL,
  category VARCHAR(40) NOT NULL,
  description TEXT NOT NULL,
  location VARCHAR(140) NOT NULL,
  item_date DATE NOT NULL,
  photo_filename VARCHAR(100),
  status VARCHAR(12) NOT NULL,
  created_at DATETIME NOT NULL,
  updated_at DATETIME NOT NULL,
  PRIMARY KEY (id),
  CONSTRAINT ck_report_kind CHECK (kind IN ('lost','found')),
  CONSTRAINT ck_report_status CHECK (status IN ('open','claimed','returned','closed')),
  FOREIGN KEY(author_id) REFERENCES users (id)
);

CREATE INDEX ix_reports_author_id ON reports (author_id);
CREATE INDEX ix_reports_category ON reports (category);
CREATE INDEX ix_reports_item_date ON reports (item_date);
CREATE INDEX ix_reports_status ON reports (status);

CREATE TABLE verification_tokens (
  id INTEGER NOT NULL AUTO_INCREMENT,
  user_id INTEGER NOT NULL,
  token_hash VARCHAR(64) NOT NULL,
  expires_at DATETIME NOT NULL,
  used_at DATETIME,
  PRIMARY KEY (id),
  FOREIGN KEY(user_id) REFERENCES users (id),
  UNIQUE (token_hash)
);

CREATE INDEX ix_verification_tokens_user_id ON verification_tokens (user_id);

CREATE TABLE claims (
  id INTEGER NOT NULL AUTO_INCREMENT,
  report_id INTEGER NOT NULL,
  claimant_id INTEGER NOT NULL,
  explanation TEXT NOT NULL,
  evidence_filename VARCHAR(100),
  status VARCHAR(12) NOT NULL,
  admin_note TEXT,
  reviewed_by_id INTEGER,
  created_at DATETIME NOT NULL,
  reviewed_at DATETIME,
  PRIMARY KEY (id),
  CONSTRAINT uq_claim_one_per_user_item UNIQUE (report_id, claimant_id),
  CONSTRAINT ck_claim_status CHECK (status IN ('pending','approved','rejected')),
  FOREIGN KEY(report_id) REFERENCES reports (id),
  FOREIGN KEY(claimant_id) REFERENCES users (id),
  FOREIGN KEY(reviewed_by_id) REFERENCES users (id)
);

CREATE INDEX ix_claims_claimant_id ON claims (claimant_id);
CREATE INDEX ix_claims_report_id ON claims (report_id);

CREATE TABLE report_flags (
  id INTEGER NOT NULL AUTO_INCREMENT,
  report_id INTEGER NOT NULL,
  reporter_id INTEGER NOT NULL,
  reason TEXT NOT NULL,
  status VARCHAR(12) NOT NULL,
  created_at DATETIME NOT NULL,
  resolved_by_id INTEGER,
  resolved_at DATETIME,
  PRIMARY KEY (id),
  CONSTRAINT uq_one_flag_per_user_report UNIQUE (report_id, reporter_id),
  FOREIGN KEY(report_id) REFERENCES reports (id),
  FOREIGN KEY(reporter_id) REFERENCES users (id),
  FOREIGN KEY(resolved_by_id) REFERENCES users (id)
);

CREATE INDEX ix_report_flags_report_id ON report_flags (report_id);
CREATE INDEX ix_report_flags_reporter_id ON report_flags (reporter_id);

CREATE TABLE status_history (
  id INTEGER NOT NULL AUTO_INCREMENT,
  report_id INTEGER NOT NULL,
  actor_id INTEGER,
  old_status VARCHAR(12),
  new_status VARCHAR(12) NOT NULL,
  note VARCHAR(255),
  created_at DATETIME NOT NULL,
  PRIMARY KEY (id),
  FOREIGN KEY(report_id) REFERENCES reports (id),
  FOREIGN KEY(actor_id) REFERENCES users (id)
);

CREATE INDEX ix_status_history_report_id ON status_history (report_id);

CREATE TABLE messages (
  id INTEGER NOT NULL AUTO_INCREMENT,
  claim_id INTEGER NOT NULL,
  sender_id INTEGER NOT NULL,
  body TEXT NOT NULL,
  created_at DATETIME NOT NULL,
  PRIMARY KEY (id),
  FOREIGN KEY(claim_id) REFERENCES claims (id),
  FOREIGN KEY(sender_id) REFERENCES users (id)
);

CREATE INDEX ix_messages_claim_id ON messages (claim_id);
CREATE INDEX ix_messages_sender_id ON messages (sender_id);
