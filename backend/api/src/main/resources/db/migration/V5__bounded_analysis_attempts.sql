ALTER TABLE analyses
  ADD COLUMN attempt_count INTEGER NOT NULL DEFAULT 0,
  ADD CONSTRAINT ck_analyses_attempt_count CHECK (attempt_count >= 0);
