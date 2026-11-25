-- PostgreSQL 16+. Raw descriptors remain float64; ANN is a derived future index.
-- Do not alter applied migrations: introduce a new numbered migration instead.
CREATE SCHEMA IF NOT EXISTS cbvr;
CREATE TABLE IF NOT EXISTS cbvr.schema_migrations (
    version integer PRIMARY KEY,
    applied_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS cbvr.catalogs (
    catalog_id uuid PRIMARY KEY,
    created_at timestamptz NOT NULL DEFAULT now(),
    video_count integer NOT NULL CHECK (video_count > 0),
    extractor_version text NOT NULL,
    profile_id text NOT NULL,
    profile_json jsonb NOT NULL CHECK (jsonb_typeof(profile_json) = 'object')
);
CREATE TABLE IF NOT EXISTS cbvr.active_catalog (
    singleton boolean PRIMARY KEY DEFAULT true CHECK (singleton),
    catalog_id uuid NOT NULL REFERENCES cbvr.catalogs(catalog_id)
);
CREATE TABLE IF NOT EXISTS cbvr.videos (
    catalog_id uuid NOT NULL REFERENCES cbvr.catalogs(catalog_id),
    video_id text NOT NULL,
    frame_count integer NOT NULL CHECK (frame_count >= 2),
    pair_count integer NOT NULL CHECK (pair_count = frame_count - 1),
    fps double precision NOT NULL CHECK (fps > 0 AND fps < 'Infinity'::float8),
    height integer NOT NULL CHECK (height > 0),
    width integer NOT NULL CHECK (width > 0),
    PRIMARY KEY (catalog_id, video_id)
);
CREATE TABLE IF NOT EXISTS cbvr.feature_groups (
    catalog_id uuid NOT NULL,
    video_id text NOT NULL,
    group_code text NOT NULL CHECK (group_code IN ('a','b','c','d','e','f')),
    dimension smallint NOT NULL,
    vector double precision[] NOT NULL,
    valid boolean[] NOT NULL,
    observation_count integer NOT NULL CHECK (observation_count >= 0),
    observation_ratio double precision NOT NULL CHECK (observation_ratio BETWEEN 0 AND 1),
    quality_json jsonb NOT NULL CHECK (jsonb_typeof(quality_json) = 'object'),
    PRIMARY KEY (catalog_id, video_id, group_code),
    FOREIGN KEY (catalog_id, video_id) REFERENCES cbvr.videos(catalog_id, video_id),
    CHECK (dimension = CASE group_code
        WHEN 'a' THEN 16 WHEN 'b' THEN 120 WHEN 'c' THEN 24
        WHEN 'd' THEN 84 WHEN 'e' THEN 48 WHEN 'f' THEN 32 END),
    CHECK (array_ndims(vector) = 1 AND array_lower(vector, 1) = 1
           AND cardinality(vector) = dimension),
    CHECK (array_ndims(valid) = 1 AND array_lower(valid, 1) = 1
           AND cardinality(valid) = dimension),
    CHECK (array_position(vector, NULL) IS NULL AND array_position(valid, NULL) IS NULL),
    CHECK (NOT (vector && ARRAY['NaN'::float8, 'Infinity'::float8, '-Infinity'::float8]))
);
INSERT INTO cbvr.schema_migrations(version) VALUES (1) ON CONFLICT DO NOTHING;
