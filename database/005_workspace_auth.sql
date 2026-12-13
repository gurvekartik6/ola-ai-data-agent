-- Application accounts, sessions, password recovery and conversation history.
CREATE SCHEMA IF NOT EXISTS workspace;
CREATE TABLE IF NOT EXISTS workspace.accounts (
 id uuid PRIMARY KEY, name text NOT NULL CHECK (length(name) BETWEEN 1 AND 100),
 email text NOT NULL UNIQUE CHECK (email=lower(email)),
 password_hash text NOT NULL, created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS workspace.sessions (
 token_hash text PRIMARY KEY, account_id uuid NOT NULL REFERENCES workspace.accounts(id) ON DELETE CASCADE,
 expires_at timestamptz NOT NULL, created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS workspace_sessions_account_idx ON workspace.sessions(account_id);
CREATE TABLE IF NOT EXISTS workspace.password_resets (
 token_hash text PRIMARY KEY, account_id uuid NOT NULL REFERENCES workspace.accounts(id) ON DELETE CASCADE,
 expires_at timestamptz NOT NULL
);
CREATE INDEX IF NOT EXISTS workspace_reset_account_idx ON workspace.password_resets(account_id);
CREATE TABLE IF NOT EXISTS workspace.conversations (
 id uuid PRIMARY KEY, account_id uuid NOT NULL REFERENCES workspace.accounts(id) ON DELETE CASCADE,
 title text NOT NULL, created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS workspace_conversations_owner_idx ON workspace.conversations(account_id,created_at DESC);
CREATE TABLE IF NOT EXISTS workspace.messages (
 id uuid PRIMARY KEY, conversation_id uuid NOT NULL REFERENCES workspace.conversations(id) ON DELETE CASCADE,
 question text NOT NULL, result jsonb NOT NULL, created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS workspace_messages_thread_idx ON workspace.messages(conversation_id,created_at);
CREATE TABLE IF NOT EXISTS workspace.rate_limits (
 bucket text PRIMARY KEY, attempts integer NOT NULL, expires_at timestamptz NOT NULL
);
