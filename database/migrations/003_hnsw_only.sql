-- HNSW retrieves candidates for every served search. Exact is an offline oracle.
ALTER TABLE cbvr.search_runtime_config DROP COLUMN IF EXISTS strategy;
ALTER TABLE cbvr.search_runtime_config ALTER COLUMN candidate_limit SET DEFAULT 50;
ALTER TABLE cbvr.search_runtime_config ALTER COLUMN ef_search SET DEFAULT 200;
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM cbvr.schema_migrations WHERE version = 3) THEN
        UPDATE cbvr.search_runtime_config
        SET candidate_limit = 50, ef_search = 200, updated_at = now();
    END IF;
END $$;
INSERT INTO cbvr.schema_migrations(version) VALUES (3) ON CONFLICT DO NOTHING;
