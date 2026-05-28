-- init_db.sql
-- Auto-executed by PostgreSQL on first container start via /docker-entrypoint-initdb.d/
-- Provisions the pgvector and pg_trgm extensions needed by the Radiology RAG system.
-- Idempotent: safe to run against a database where extensions are already installed.

CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS pg_trgm;
