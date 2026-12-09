CREATE TABLE call_parse(
    id INTEGER PRIMARY KEY,
    station TEXT NOT NULL REFERENCES station(code),
    edition INTEGER NOT NULL REFERENCES edition(id),
    utterance TEXT NOT NULL CHECK(length(utterance) BETWEEN 1 AND 360),
    status TEXT NOT NULL CHECK(status IN ('parsed','clarify')),
    operator TEXT NOT NULL CHECK(operator IN ('admin','operator','viewer'))
);
CREATE INDEX parse_recent_station ON call_parse(station,id DESC);
CREATE INDEX parse_by_edition ON call_parse(edition,status);
CREATE VIEW open_clarifications AS
    SELECT id,station,edition,utterance
    FROM call_parse
    WHERE status='clarify';
