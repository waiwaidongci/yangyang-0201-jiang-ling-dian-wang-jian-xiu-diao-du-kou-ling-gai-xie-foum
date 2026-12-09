CREATE TABLE edition(
    id INTEGER PRIMARY KEY,
    station TEXT NOT NULL REFERENCES station(code),
    parent INTEGER REFERENCES edition(id),
    change_note TEXT NOT NULL,
    issued_by TEXT,
    digest TEXT,
    UNIQUE(id,station),
    CHECK((issued_by IS NULL)=(digest IS NULL)),
    CHECK(parent IS NULL OR parent < id)
);
CREATE TABLE edition_phrase(
    edition INTEGER NOT NULL REFERENCES edition(id),
    phrase INTEGER NOT NULL REFERENCES phrase(id),
    PRIMARY KEY(edition,phrase)
);
CREATE TABLE live_edition(
    station TEXT PRIMARY KEY REFERENCES station(code),
    edition INTEGER NOT NULL UNIQUE,
    FOREIGN KEY(edition,station) REFERENCES edition(id,station)
);
CREATE INDEX editions_by_station ON edition(station,id DESC);
CREATE INDEX edition_phrase_history ON edition_phrase(phrase,edition);
CREATE VIEW issued_dictionary AS
    SELECT e.id,e.station,e.parent,e.digest
    FROM edition e JOIN live_edition l ON l.edition=e.id;
