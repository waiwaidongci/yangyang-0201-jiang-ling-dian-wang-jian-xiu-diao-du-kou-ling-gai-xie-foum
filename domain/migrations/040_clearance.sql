CREATE TABLE clearance(
    token TEXT PRIMARY KEY,
    reference TEXT NOT NULL UNIQUE,
    call INTEGER NOT NULL UNIQUE REFERENCES call_parse(id),
    station TEXT NOT NULL,
    edition INTEGER NOT NULL,
    equipment TEXT NOT NULL REFERENCES equipment(code),
    equipment_revision INTEGER NOT NULL CHECK(equipment_revision>0),
    action TEXT NOT NULL CHECK(action IN ('deenergize','energize','inspect')),
    modifiers TEXT NOT NULL,
    dispatcher TEXT NOT NULL,
    signed_by TEXT,
    CHECK(signed_by IS NULL OR signed_by <> dispatcher),
    FOREIGN KEY(edition,station) REFERENCES edition(id,station)
);
CREATE TABLE clearance_log(
    token TEXT PRIMARY KEY REFERENCES clearance(token),
    actor TEXT NOT NULL,
    decision TEXT NOT NULL CHECK(decision='signed')
);
CREATE INDEX clearance_equipment ON clearance(equipment,equipment_revision);
CREATE VIEW open_clearances AS
    SELECT * FROM clearance
    WHERE signed_by IS NULL;
