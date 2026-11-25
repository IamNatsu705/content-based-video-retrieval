-- Derived pgvector candidate index. The float64 A--F rows remain authoritative.
-- This table contains only the currently published catalog and can be rebuilt.
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS cbvr.search_group_vectors (
    catalog_id uuid NOT NULL,
    video_id text NOT NULL,
    group_code text NOT NULL CHECK (group_code IN ('a','b','c','d','e','f')),
    ann_vector vector NOT NULL,
    valid_fraction real NOT NULL CHECK (valid_fraction BETWEEN 0 AND 1),
    PRIMARY KEY (catalog_id, video_id, group_code),
    FOREIGN KEY (catalog_id, video_id, group_code)
        REFERENCES cbvr.feature_groups(catalog_id, video_id, group_code)
        ON DELETE CASCADE,
    CHECK (vector_dims(ann_vector) = CASE group_code
        WHEN 'a' THEN 16 WHEN 'b' THEN 120 WHEN 'c' THEN 24
        WHEN 'd' THEN 84 WHEN 'e' THEN 48 WHEN 'f' THEN 32 END)
);

-- One graph per feature space. Keeping only active-catalog derived rows prevents
-- old immutable snapshots from reducing ANN recall or growing these indexes.
CREATE INDEX IF NOT EXISTS search_group_vectors_a_hnsw
    ON cbvr.search_group_vectors USING hnsw ((ann_vector::vector(16)) vector_l2_ops)
    WHERE group_code = 'a';
CREATE INDEX IF NOT EXISTS search_group_vectors_b_hnsw
    ON cbvr.search_group_vectors USING hnsw ((ann_vector::vector(120)) vector_l2_ops)
    WHERE group_code = 'b';
CREATE INDEX IF NOT EXISTS search_group_vectors_c_hnsw
    ON cbvr.search_group_vectors USING hnsw ((ann_vector::vector(24)) vector_l2_ops)
    WHERE group_code = 'c';
CREATE INDEX IF NOT EXISTS search_group_vectors_d_hnsw
    ON cbvr.search_group_vectors USING hnsw ((ann_vector::vector(84)) vector_l2_ops)
    WHERE group_code = 'd';
CREATE INDEX IF NOT EXISTS search_group_vectors_e_hnsw
    ON cbvr.search_group_vectors USING hnsw ((ann_vector::vector(48)) vector_l2_ops)
    WHERE group_code = 'e';
CREATE INDEX IF NOT EXISTS search_group_vectors_f_hnsw
    ON cbvr.search_group_vectors USING hnsw ((ann_vector::vector(32)) vector_l2_ops)
    WHERE group_code = 'f';

-- A new catalog starts in exact mode. Calibration may promote it to HNSW only
-- after measuring Top-5 agreement and latency against the exact implementation.
CREATE TABLE IF NOT EXISTS cbvr.search_runtime_config (
    catalog_id uuid PRIMARY KEY REFERENCES cbvr.catalogs(catalog_id) ON DELETE CASCADE,
    strategy text NOT NULL DEFAULT 'exact'
        CHECK (strategy IN ('exact', 'hnsw_rerank')),
    candidate_limit integer NOT NULL DEFAULT 100
        CHECK (candidate_limit BETWEEN 5 AND 1000),
    ef_search integer NOT NULL DEFAULT 100
        CHECK (ef_search BETWEEN 5 AND 2000),
    evaluated_queries integer NOT NULL DEFAULT 0 CHECK (evaluated_queries >= 0),
    top5_agreement double precision,
    recall_at_5 double precision,
    exact_p95_ms double precision,
    hybrid_p95_ms double precision,
    updated_at timestamptz NOT NULL DEFAULT now(),
    CHECK (top5_agreement IS NULL OR top5_agreement BETWEEN 0 AND 1),
    CHECK (recall_at_5 IS NULL OR recall_at_5 BETWEEN 0 AND 1),
    CHECK (exact_p95_ms IS NULL OR exact_p95_ms >= 0),
    CHECK (hybrid_p95_ms IS NULL OR hybrid_p95_ms >= 0)
);

INSERT INTO cbvr.schema_migrations(version) VALUES (2) ON CONFLICT DO NOTHING;
