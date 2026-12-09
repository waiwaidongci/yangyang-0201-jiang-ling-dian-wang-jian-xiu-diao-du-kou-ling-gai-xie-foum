CREATE TABLE station(
    code TEXT PRIMARY KEY CHECK(length(code) BETWEEN 1 AND 60),
    name TEXT NOT NULL CHECK(length(name)>0),
    district TEXT NOT NULL,
    dispatchable INTEGER NOT NULL DEFAULT 1 CHECK(dispatchable IN (0,1)),
    UNIQUE(district,name)
);
CREATE TABLE equipment(
    code TEXT PRIMARY KEY,
    station TEXT NOT NULL REFERENCES station(code),
    circuit TEXT NOT NULL,
    voltage INTEGER NOT NULL CHECK(voltage > 0),
    revision INTEGER NOT NULL DEFAULT 1 CHECK(revision > 0),
    UNIQUE(station,circuit)
);
CREATE TABLE isolation(
    equipment TEXT NOT NULL REFERENCES equipment(code),
    placed_at_revision INTEGER NOT NULL CHECK(placed_at_revision > 1),
    reason TEXT NOT NULL CHECK(length(reason)>0),
    released_at_revision INTEGER,
    CHECK(released_at_revision IS NULL OR released_at_revision > placed_at_revision),
    PRIMARY KEY(equipment,placed_at_revision)
);
CREATE UNIQUE INDEX only_one_live_isolation
    ON isolation(equipment) WHERE released_at_revision IS NULL;
CREATE INDEX station_equipment ON equipment(station,circuit);
CREATE VIEW current_isolation AS
    SELECT equipment,reason,placed_at_revision
    FROM isolation
    WHERE released_at_revision IS NULL;
