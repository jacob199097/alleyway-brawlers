-- Logins (backend/utils/sessions.js): ones given before this don't count any more (set when the password is changed)
ALTER TABLE players ADD COLUMN IF NOT EXISTS sessions_from TIMESTAMPTZ;
