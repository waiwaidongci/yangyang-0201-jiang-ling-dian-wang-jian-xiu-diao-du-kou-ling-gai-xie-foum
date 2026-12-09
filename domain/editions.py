"""以站区为单位签发口令用词列表。"""
from collections import defaultdict
from hashlib import sha256

from domain import phrasebook, topology
from runtime.errors import BusinessError

def lookup(conn, revision):
    row = conn.execute("SELECT * FROM edition WHERE id=?", (revision,)).fetchone()
    if row is None:
        raise BusinessError("Unknown dictionary edition", 404, code="unknown_edition")
    return row

def current(conn, station):
    return conn.execute(
        """
        SELECT e.* FROM live_edition live JOIN edition e ON e.id=live.edition
        WHERE live.station=?
        """,
        (station,),
    ).fetchone()

def open_draft(conn, body, role):
    area = topology.station(conn, topology.label(body, "station"))
    base = current(conn, area["code"])
    edition = conn.execute(
        "INSERT INTO edition(station,parent,change_note) VALUES (?,?,?)",
        (area["code"], base["id"] if base else None, topology.label(body, "note", 140)),
    ).lastrowid
    return dict(lookup(conn, edition))

def attach(conn, body, role):
    row = lookup(conn, topology.integer(body, "edition", 1))
    phrase = phrasebook.entry(conn, topology.integer(body, "phrase", 1))
    if row["issued_by"] is not None:
        raise BusinessError("Dictionary already issued", code="immutable_edition")
    if phrase["station"] not in (None, row["station"]):
        raise BusinessError("Phrase belongs to a different station", code="phrase_scope")
    if phrase["retired"] or phrase["reviewer"] is None:
        raise BusinessError("Phrase requires live review", code="phrase_unapproved")
    conn.execute("INSERT INTO edition_phrase VALUES (?,?)", (row["id"], phrase["id"]))
    return {"edition": row["id"], "phrase": phrase["id"]}

def rows(conn, revision):
    return conn.execute(
        """
        SELECT p.* FROM phrase p JOIN edition_phrase edge ON edge.phrase=p.id
        WHERE edge.edition=?
        ORDER BY p.surface,p.category,p.id
        """,
        (revision,),
    ).fetchall()

def publish(conn, body, role):
    draft = lookup(conn, topology.integer(body, "edition", 1))
    if draft["issued_by"]:
        raise BusinessError("Edition was already issued", code="immutable_edition")
    base = current(conn, draft["station"])
    if draft["parent"] != (base["id"] if base else None):
        raise BusinessError("A newer dictionary was issued", code="stale_parent")
    phrases = rows(conn, draft["id"])
    categories = {row["category"] for row in phrases}
    if not {"equipment", "action", "negation"} <= categories:
        raise BusinessError("Equipment, action and negation required", 422, code="missing_coverage")
    duplicates = defaultdict(set)
    for row in phrases:
        if row["retired"] or row["reviewer"] is None:
            raise BusinessError("Edition includes a withdrawn phrase", code="withdrawn_entry")
        duplicates[row["surface"]].add((row["category"], row["target"]))
    if any(len(meaning) > 1 for meaning in duplicates.values()):
        raise BusinessError("Conflicting token meanings require arbitration", code="ambiguous_phrase")
    digest = sha256("\n".join(
        f'{p["id"]}:{p["category"]}:{p["surface"]}:{p["target"]}' for p in phrases
    ).encode()).hexdigest()
    conn.execute(
        "UPDATE edition SET issued_by=?,digest=? WHERE id=?",
        (topology.label(body, "issuer"), digest, draft["id"]),
    )
    conn.execute(
        """
        INSERT INTO live_edition VALUES (?,?)
        ON CONFLICT(station) DO UPDATE SET edition=excluded.edition
        """,
        (draft["station"], draft["id"]),
    )
    return dict(lookup(conn, draft["id"]))

def inspect(conn, body, role):
    row = lookup(conn, topology.integer(body, "edition", 1))
    active = current(conn, row["station"])
    return {"edition": dict(row), "active": bool(active and active["id"] == row["id"]),
            "phrases": [dict(phrase) for phrase in rows(conn, row["id"])]}


def compare(conn, body, role):
    baseline = lookup(conn, topology.integer(body, "from", 1))
    candidate = lookup(conn, topology.integer(body, "to", 1))
    if baseline["station"] != candidate["station"]:
        raise BusinessError("Compare editions in the same station", code="edition_scope")
    left = {row["id"]: row for row in rows(conn, baseline["id"])}
    right = {row["id"]: row for row in rows(conn, candidate["id"])}
    added = sorted(right.keys() - left.keys())
    removed = sorted(left.keys() - right.keys())
    withdrawn = [key for key in sorted(right) if right[key]["retired"]]
    return {"station": candidate["station"], "add": added, "remove": removed,
            "withdrawn": withdrawn, "candidate_parent": candidate["parent"]}


def timeline(conn, body, role):
    area = topology.station(conn, topology.label(body, "station"))
    active = current(conn, area["code"])
    ledger = conn.execute(
        """
        SELECT edition.id,edition.parent,edition.issued_by,edition.change_note,count(p.phrase) AS phrases
        FROM edition LEFT JOIN edition_phrase p ON p.edition=edition.id
        WHERE edition.station=? GROUP BY edition.id ORDER BY edition.id DESC
        """,
        (area["code"],),
    )
    return {"station": area["code"], "active": active["id"] if active else None,
            "editions": [dict(row) for row in ledger]}
