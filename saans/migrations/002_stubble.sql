-- Stubble-smoke assessments (Phase 3, D-018). One row per run per heuristic version.
-- features_json holds every input number as of that moment, so a model trained later can
-- use exactly what was knowable then (no look-ahead), and so heuristic versions can be compared.
CREATE TABLE stubble_assessments (
    as_of         TEXT NOT NULL,       -- UTC; when the assessment was made
    version       TEXT NOT NULL,       -- e.g. stubble-v1
    run_id        INTEGER REFERENCES runs(id),
    level         TEXT NOT NULL,       -- none | watch | likely | unknown
    valid_from    TEXT NOT NULL,       -- the 12-48 h window the warning is about (UTC)
    valid_to      TEXT NOT NULL,
    features_json TEXT NOT NULL,
    PRIMARY KEY (as_of, version)
);
