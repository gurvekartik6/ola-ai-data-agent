-- Account-isolated source catalog, uploaded files, and synchronization history.
CREATE TABLE IF NOT EXISTS workspace.data_sources (
 id uuid PRIMARY KEY,
 account_id uuid NOT NULL REFERENCES workspace.accounts(id) ON DELETE CASCADE,
 name text NOT NULL CHECK(length(name) BETWEEN 1 AND 100),
 kind text NOT NULL CHECK(kind IN ('postgres','file')),
 config jsonb NOT NULL DEFAULT '{}',
 encrypted_password text,
 catalog jsonb NOT NULL DEFAULT '{}',
 file_rows jsonb,
 created_at timestamptz NOT NULL DEFAULT now(),
 refreshed_at timestamptz,
 refresh_minutes integer NOT NULL DEFAULT 60 CHECK(refresh_minutes BETWEEN 15 AND 1440),
 CHECK ((kind='file' AND file_rows IS NOT NULL AND encrypted_password IS NULL) OR
        (kind='postgres' AND file_rows IS NULL AND encrypted_password IS NOT NULL))
);
CREATE INDEX IF NOT EXISTS workspace_sources_owner_idx ON workspace.data_sources(account_id,created_at DESC);
CREATE TABLE IF NOT EXISTS workspace.source_sync_runs (
 id uuid PRIMARY KEY,
 account_id uuid NOT NULL REFERENCES workspace.accounts(id) ON DELETE CASCADE,
 source_id uuid NOT NULL REFERENCES workspace.data_sources(id) ON DELETE CASCADE,
 status text NOT NULL CHECK(status IN ('success','failed')),
 created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS workspace_sync_owner_idx ON workspace.source_sync_runs(account_id,created_at DESC);
ALTER TABLE workspace.conversations ADD COLUMN IF NOT EXISTS source_id uuid REFERENCES workspace.data_sources(id);
ALTER TABLE workspace.data_sources ENABLE ROW LEVEL SECURITY;
ALTER TABLE workspace.data_sources FORCE ROW LEVEL SECURITY;
ALTER TABLE workspace.source_sync_runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE workspace.source_sync_runs FORCE ROW LEVEL SECURITY;
CREATE POLICY sources_account_scope ON workspace.data_sources USING (account_id::text = current_setting('datahelm.account_id',true)) WITH CHECK (account_id::text = current_setting('datahelm.account_id',true));
CREATE POLICY sync_account_scope ON workspace.source_sync_runs USING (account_id::text = current_setting('datahelm.account_id',true)) WITH CHECK (account_id::text = current_setting('datahelm.account_id',true));
GRANT SELECT,INSERT,UPDATE,DELETE ON workspace.data_sources,workspace.source_sync_runs TO datahelm_workspace;
