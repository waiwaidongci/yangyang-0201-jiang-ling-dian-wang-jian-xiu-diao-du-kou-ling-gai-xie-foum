CREATE TABLE phrase(
    id INTEGER PRIMARY KEY,
    station TEXT REFERENCES station(code),
    category TEXT NOT NULL CHECK(category IN ('equipment','action','negation','modifier')),
    surface TEXT NOT NULL CHECK(length(surface)>0),
    target TEXT NOT NULL,
    clerk TEXT NOT NULL,
    recording TEXT NOT NULL,
    reviewer TEXT,
    retired INTEGER NOT NULL DEFAULT 0 CHECK(retired IN (0,1)),
    retired_reason TEXT,
    CHECK(category <> 'equipment' OR station IS NOT NULL),
    CHECK(reviewer IS NULL OR reviewer <> clerk),
    CHECK(retired = 0 OR retired_reason IS NOT NULL)
);
CREATE UNIQUE INDEX unique_live_local_phrase
    ON phrase(station,surface,category) WHERE retired=0 AND station IS NOT NULL;
CREATE UNIQUE INDEX unique_live_global_phrase
    ON phrase(surface,category) WHERE retired=0 AND station IS NULL;
CREATE INDEX phrase_queue ON phrase(station,reviewer,retired,category);
CREATE VIEW reviewed_phrase AS
    SELECT id,station,category,surface,target,recording,reviewer
    FROM phrase
    WHERE reviewer IS NOT NULL AND retired=0;
