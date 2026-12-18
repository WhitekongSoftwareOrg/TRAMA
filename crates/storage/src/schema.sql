CREATE TABLE projects(path TEXT PRIMARY KEY);
CREATE TABLE scheduled_actions(
    id TEXT PRIMARY KEY, instance TEXT NOT NULL, pid INTEGER NOT NULL, stamp TEXT NOT NULL,
    owner TEXT NOT NULL, scope TEXT NOT NULL, generation TEXT NOT NULL,
    dedup TEXT NOT NULL, due TEXT NOT NULL, action TEXT NOT NULL, args TEXT NOT NULL,
    destination TEXT NOT NULL, state TEXT NOT NULL DEFAULT 'pending', result TEXT,
    UNIQUE(owner,scope,dedup)
);
CREATE INDEX scheduled_due ON scheduled_actions(instance,state,due);
CREATE TABLE project_bases(project TEXT PRIMARY KEY, ref TEXT NOT NULL);
CREATE TABLE pull_requests(
    host TEXT, repo TEXT, branch TEXT, url TEXT NOT NULL, PRIMARY KEY(host, repo, branch)
);
CREATE TABLE free_tabs(name TEXT PRIMARY KEY);
CREATE TABLE agents(
    name TEXT PRIMARY KEY, project TEXT, mode TEXT, spec TEXT, initial TEXT,
    tool TEXT DEFAULT 'codex');
CREATE TABLE agent_origins(
    name TEXT PRIMARY KEY, phase TEXT, folder TEXT, pid INTEGER, stamp TEXT
);
CREATE TABLE developments(
    name TEXT PRIMARY KEY, folder TEXT NOT NULL, spec TEXT NOT NULL, prior TEXT NOT NULL, finished TEXT
);
CREATE TABLE agy_history(
    id TEXT PRIMARY KEY, cwd TEXT NOT NULL, title TEXT, updated REAL NOT NULL
);
CREATE TABLE agent_runs(
    name TEXT PRIMARY KEY, started REAL, native TEXT
);
CREATE TABLE branch_reviews(
    project TEXT, name TEXT, host TEXT, repo TEXT, base TEXT, number INTEGER,
    state TEXT, head TEXT, PRIMARY KEY(project, name, host, repo)
);
CREATE TABLE branch_origins(
    project TEXT, name TEXT, ref TEXT NOT NULL, PRIMARY KEY(project, name)
);
CREATE TABLE branches(
    project TEXT, name TEXT PRIMARY KEY, tree TEXT, folder TEXT,
    origin TEXT, initial TEXT, generated TEXT, seed TEXT,
    base TEXT DEFAULT '');
