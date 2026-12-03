ALTER TABLE analyses
  ADD COLUMN deleted_from_status VARCHAR(16);

CREATE TABLE fish (
  id UUID PRIMARY KEY,
  user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  tank_id UUID NOT NULL REFERENCES tanks(id) ON DELETE CASCADE,
  name VARCHAR(80) NOT NULL,
  notes TEXT,
  active BOOLEAN NOT NULL DEFAULT TRUE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX uq_fish_tank_name_ci ON fish(tank_id, lower(name));
CREATE INDEX idx_fish_user_tank ON fish(user_id, tank_id, created_at DESC);

CREATE TABLE tracks (
  id UUID PRIMARY KEY,
  analysis_id UUID NOT NULL REFERENCES analyses(id) ON DELETE CASCADE,
  fish_id UUID REFERENCES fish(id) ON DELETE SET NULL,
  track_label VARCHAR(80) NOT NULL,
  start_seconds NUMERIC(9,3) NOT NULL DEFAULT 0,
  end_seconds NUMERIC(9,3) NOT NULL,
  mean_speed_ratio NUMERIC(10,5),
  direction_changes_per_sec NUMERIC(10,5),
  isolation_seconds NUMERIC(9,3),
  surface_time_pct NUMERIC(6,2),
  bottom_time_pct NUMERIC(6,2),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  CONSTRAINT uq_tracks_analysis_label UNIQUE (analysis_id, track_label),
  CONSTRAINT ck_tracks_time_range CHECK (start_seconds >= 0 AND end_seconds >= start_seconds)
);
CREATE INDEX idx_tracks_analysis ON tracks(analysis_id, start_seconds);

CREATE TABLE stress_events (
  id UUID PRIMARY KEY,
  user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  tank_id UUID NOT NULL REFERENCES tanks(id) ON DELETE CASCADE,
  analysis_id UUID NOT NULL REFERENCES analyses(id) ON DELETE CASCADE,
  track_id UUID REFERENCES tracks(id) ON DELETE SET NULL,
  track_label VARCHAR(80),
  start_seconds NUMERIC(9,3) NOT NULL,
  end_seconds NUMERIC(9,3) NOT NULL,
  behaviour VARCHAR(160) NOT NULL,
  possible_cause VARCHAR(255),
  suggestion TEXT,
  severity VARCHAR(16) NOT NULL DEFAULT 'LOW',
  resolved BOOLEAN NOT NULL DEFAULT FALSE,
  resolved_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  CONSTRAINT ck_stress_event_severity CHECK (severity IN ('LOW','MEDIUM','HIGH')),
  CONSTRAINT ck_stress_event_time CHECK (start_seconds >= 0 AND end_seconds >= start_seconds)
);
CREATE INDEX idx_stress_events_user_created ON stress_events(user_id, created_at DESC);
CREATE INDEX idx_stress_events_tank_resolved ON stress_events(tank_id, resolved, created_at DESC);
CREATE INDEX idx_stress_events_analysis ON stress_events(analysis_id);

CREATE TABLE notifications (
  id UUID PRIMARY KEY,
  user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  analysis_id UUID REFERENCES analyses(id) ON DELETE SET NULL,
  event_id UUID REFERENCES stress_events(id) ON DELETE SET NULL,
  notification_type VARCHAR(40) NOT NULL,
  title VARCHAR(160) NOT NULL,
  message TEXT NOT NULL,
  read_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_notifications_user_created ON notifications(user_id, created_at DESC);
CREATE INDEX idx_notifications_unread ON notifications(user_id, read_at) WHERE read_at IS NULL;
