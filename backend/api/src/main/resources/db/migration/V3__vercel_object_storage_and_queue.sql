ALTER TABLE analyses
  DROP CONSTRAINT IF EXISTS analyses_status_check;

ALTER TABLE analyses
  ADD CONSTRAINT ck_analyses_status_v3
  CHECK (status IN ('UPLOADING', 'QUEUED', 'RUNNING', 'DONE', 'FAILED', 'DELETED'));

ALTER TABLE analyses
  ALTER COLUMN duration_seconds DROP NOT NULL;

ALTER TABLE analyses
  ADD COLUMN upload_expires_at TIMESTAMPTZ,
  ADD COLUMN deleted_at TIMESTAMPTZ,
  ADD COLUMN purge_at TIMESTAMPTZ,
  ADD COLUMN annotated_object_key VARCHAR(255);

CREATE INDEX idx_analyses_queued_created
  ON analyses(status, created_at)
  WHERE status = 'QUEUED';

CREATE INDEX idx_analyses_recycle_purge
  ON analyses(purge_at)
  WHERE status = 'DELETED';
