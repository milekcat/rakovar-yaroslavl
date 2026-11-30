CREATE TABLE marina_games (
 guest_id TEXT NOT NULL REFERENCES visitors(guest_id), game TEXT NOT NULL,
 revision INTEGER NOT NULL CHECK(revision>=0), session_id TEXT NOT NULL,
 state_json TEXT NOT NULL, updated_at TEXT NOT NULL, PRIMARY KEY(guest_id,game)
);
CREATE TABLE marina_progress (
 guest_id TEXT NOT NULL REFERENCES visitors(guest_id), game TEXT NOT NULL, level INTEGER NOT NULL,
 best_score INTEGER NOT NULL CHECK(best_score>=0), stars INTEGER NOT NULL CHECK(stars>=0),
 xp INTEGER NOT NULL CHECK(xp>=0), completed_at TEXT NOT NULL, PRIMARY KEY(guest_id,game,level)
);
CREATE TABLE marina_settings (
 game TEXT PRIMARY KEY, shown INTEGER NOT NULL CHECK(shown IN (0,1))
);
