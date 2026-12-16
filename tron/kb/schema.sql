PRAGMA journal_mode=WAL;
-- Derived from markdown by the ingest commands; never exported (the files are the source of truth).
CREATE TABLE IF NOT EXISTS docs (
  id TEXT PRIMARY KEY, kind TEXT, domain TEXT, source TEXT, heading TEXT, body TEXT, sources TEXT DEFAULT '[]',
  private TEXT DEFAULT '', meta TEXT DEFAULT '{}', as_of TEXT,
  tags TEXT DEFAULT '[]', origin TEXT, created_at TEXT, updated_at TEXT);
CREATE INDEX IF NOT EXISTS docs_source ON docs(source);
CREATE TABLE IF NOT EXISTS topics (
  id TEXT PRIMARY KEY, name TEXT, summary TEXT, seed_file TEXT, entries INTEGER,
  tags TEXT DEFAULT '[]', origin TEXT, created_at TEXT, updated_at TEXT);
-- Curated by tron and its curator; kb/export/<type>.jsonl is the tracked source of truth.
CREATE TABLE IF NOT EXISTS lessons (
  id TEXT PRIMARY KEY, rule TEXT, why TEXT, trigger_quote TEXT, applies_to TEXT, run_id TEXT,
  tags TEXT DEFAULT '[]', origin TEXT, created_at TEXT, updated_at TEXT);
CREATE TABLE IF NOT EXISTS decisions (
  id TEXT PRIMARY KEY, statement TEXT, quote TEXT, date TEXT, source TEXT, project TEXT, run_id TEXT,
  tags TEXT DEFAULT '[]', origin TEXT, created_at TEXT, updated_at TEXT);
CREATE TABLE IF NOT EXISTS projects (
  id TEXT PRIMARY KEY, title TEXT, year TEXT, quarter TEXT, stage TEXT, owner TEXT, summary TEXT, links TEXT,
  next_step TEXT, run_id TEXT,
  tags TEXT DEFAULT '[]', origin TEXT, created_at TEXT, updated_at TEXT);
CREATE TABLE IF NOT EXISTS dependencies (
  id TEXT PRIMARY KEY, project TEXT, needs TEXT, kind TEXT, owner TEXT, status TEXT, needed_by TEXT, note TEXT,
  source TEXT, run_id TEXT,
  tags TEXT DEFAULT '[]', origin TEXT, created_at TEXT, updated_at TEXT);
CREATE TABLE IF NOT EXISTS estimates (
  id TEXT PRIMARY KEY, project TEXT, task TEXT, size TEXT, estimate_days REAL, actual_days REAL, reason TEXT,
  source TEXT, run_id TEXT,
  tags TEXT DEFAULT '[]', origin TEXT, created_at TEXT, updated_at TEXT);
CREATE TABLE IF NOT EXISTS runs_index (
  id TEXT PRIMARY KEY, run_id TEXT, date TEXT, type TEXT, request TEXT, outcome TEXT, corrections_count INTEGER,
  tags TEXT DEFAULT '[]', origin TEXT, created_at TEXT, updated_at TEXT);
-- The list that waits for the user's yes. Holds mail and ticket text: exported under TRON_HOME, never in the repo.
CREATE TABLE IF NOT EXISTS intake (
  id TEXT PRIMARY KEY, source TEXT, source_id TEXT, kind TEXT, title TEXT, summary TEXT, evidence TEXT,
  severity TEXT, proposed_action TEXT, payload TEXT, related TEXT, status TEXT, user_words TEXT, snooze_until TEXT,
  result_ref TEXT, first_seen TEXT, last_seen TEXT,
  tags TEXT DEFAULT '[]', origin TEXT, created_at TEXT, updated_at TEXT);
CREATE VIRTUAL TABLE IF NOT EXISTS fts USING fts5(
  etype UNINDEXED, eid UNINDEXED, title, body, tokenize = 'unicode61 remove_diacritics 2');
