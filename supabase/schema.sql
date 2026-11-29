-- Schema PostgreSQL di Astro (Supabase). Idempotente. NON cancella dati.
-- Il backend si collega con DATABASE_URL e filtra SEMPRE per user_id (= claim `sub` del token Google/Supabase).
-- Row Level Security è attiva SENZA policy per i ruoli `anon` e `authenticated`: chi usasse direttamente
-- la chiave pubblica di Supabase (API REST) non può leggere né scrivere nulla. Solo il backend (ruolo `postgres`,
-- che bypassa RLS) accede ai dati.
CREATE TABLE IF NOT EXISTS charts (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id TEXT NOT NULL, name TEXT NOT NULL, input_json TEXT NOT NULL,
    created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS return_archive (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id TEXT NOT NULL, chart_id BIGINT NOT NULL, body TEXT NOT NULL, year INTEGER NOT NULL,
    idx INTEGER NOT NULL DEFAULT 0, place_json TEXT NOT NULL, jd DOUBLE PRECISION NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS orb_profiles (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id TEXT NOT NULL, name TEXT NOT NULL, kind TEXT NOT NULL CHECK (kind IN ('natal','transit')),
    config_json TEXT NOT NULL, updated_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS saved_items (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id TEXT NOT NULL, kind TEXT NOT NULL, name TEXT NOT NULL, data_json TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS preferences (
    user_id TEXT PRIMARY KEY, data_json TEXT NOT NULL, updated_at TEXT NOT NULL);

CREATE INDEX IF NOT EXISTS ix_charts_user ON charts(user_id);
CREATE INDEX IF NOT EXISTS ix_ret_user ON return_archive(user_id, chart_id);
CREATE UNIQUE INDEX IF NOT EXISTS ux_ret ON return_archive(user_id, chart_id, body, year, idx, place_json);
CREATE UNIQUE INDEX IF NOT EXISTS ux_orb ON orb_profiles(user_id, name);
CREATE INDEX IF NOT EXISTS ix_items_user ON saved_items(user_id, kind);

ALTER TABLE charts ENABLE ROW LEVEL SECURITY;
ALTER TABLE return_archive ENABLE ROW LEVEL SECURITY;
ALTER TABLE orb_profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE saved_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE preferences ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON charts, return_archive, orb_profiles, saved_items, preferences FROM anon, authenticated;
