-- Universal CSV workspace. No domain-specific tables or external database credentials.
CREATE TABLE IF NOT EXISTS workspace.csv_datasets (
 id uuid PRIMARY KEY, account_id uuid NOT NULL REFERENCES workspace.accounts(id) ON DELETE CASCADE,
 name text NOT NULL CHECK(length(name) BETWEEN 1 AND 150), byte_count bigint NOT NULL CHECK(byte_count BETWEEN 0 AND 20000000),
 row_count integer NOT NULL DEFAULT 0 CHECK(row_count BETWEEN 0 AND 100000),
 chunk_count integer NOT NULL DEFAULT 0 CHECK(chunk_count>=0), metadata jsonb NOT NULL DEFAULT '{}',
 created_at timestamptz NOT NULL DEFAULT now(), UNIQUE(account_id,id)
);
CREATE INDEX IF NOT EXISTS csv_datasets_owner_idx ON workspace.csv_datasets(account_id,created_at DESC);
CREATE TABLE IF NOT EXISTS workspace.csv_chunks (
 account_id uuid NOT NULL, dataset_id uuid NOT NULL, chunk_no integer NOT NULL CHECK(chunk_no>=0),
 rows_json jsonb NOT NULL CHECK(jsonb_typeof(rows_json)='array'), PRIMARY KEY(dataset_id,chunk_no),
 FOREIGN KEY(account_id,dataset_id) REFERENCES workspace.csv_datasets(account_id,id) ON DELETE CASCADE
);
ALTER TABLE workspace.conversations ADD COLUMN IF NOT EXISTS dataset_id uuid;
ALTER TABLE workspace.conversations ADD CONSTRAINT csv_conversation_dataset_fk FOREIGN KEY(account_id,dataset_id) REFERENCES workspace.csv_datasets(account_id,id) ON DELETE CASCADE;
ALTER TABLE workspace.csv_datasets ENABLE ROW LEVEL SECURITY;
ALTER TABLE workspace.csv_datasets FORCE ROW LEVEL SECURITY;
ALTER TABLE workspace.csv_chunks ENABLE ROW LEVEL SECURITY;
ALTER TABLE workspace.csv_chunks FORCE ROW LEVEL SECURITY;
CREATE POLICY csv_dataset_scope ON workspace.csv_datasets USING (account_id::text=current_setting('datahelm.account_id',true)) WITH CHECK (account_id::text=current_setting('datahelm.account_id',true));
CREATE POLICY csv_chunk_scope ON workspace.csv_chunks USING (account_id::text=current_setting('datahelm.account_id',true)) WITH CHECK (account_id::text=current_setting('datahelm.account_id',true));
GRANT SELECT,INSERT,UPDATE,DELETE ON workspace.csv_datasets,workspace.csv_chunks TO datahelm_workspace;
