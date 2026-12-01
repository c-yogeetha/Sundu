CREATE TABLE analyses (
  id UUID PRIMARY KEY,
  user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  tank_id UUID NOT NULL REFERENCES tanks(id) ON DELETE CASCADE,
  original_filename VARCHAR(255) NOT NULL,
  stored_filename VARCHAR(80) NOT NULL UNIQUE,
  view_type VARCHAR(8) NOT NULL CHECK (view_type IN ('side','top')),
  fish_name VARCHAR(80),
  seen_before BOOLEAN NOT NULL DEFAULT FALSE,
  status VARCHAR(16) NOT NULL CHECK (status IN ('QUEUED','RUNNING','DONE','FAILED')),
  progress INTEGER NOT NULL DEFAULT 0 CHECK (progress BETWEEN 0 AND 100),
  duration_seconds NUMERIC(7,2) NOT NULL,
  file_size_bytes BIGINT NOT NULL,
  error_message VARCHAR(500),
  result_json TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_analyses_user_created ON analyses(user_id,created_at DESC);
CREATE INDEX idx_analyses_status ON analyses(status,created_at);
