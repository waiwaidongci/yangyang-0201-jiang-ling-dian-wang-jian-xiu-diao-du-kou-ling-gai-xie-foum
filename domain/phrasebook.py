"""调度方言词汇、作用范围与双人审核。"""
import re
import unicodedata

from domain import topology
from runtime.errors import BusinessError

CATEGORY = frozenset({"equipment", "action", "negation", "modifier"})
ACTIONS = frozenset({"deenergize", "energize", "inspect"})
MODIFIERS = frozenset({"remote", "onsite", "after-check"})

def normalize(text):
    canonical = unicodedata.normalize("NFKC", text).casefold()
    canonical = re.sub(r"[，。！？,!?;；:：]+", " ", canonical)
    return " ".join(canonical.split())

def entry(conn, identifier):
    row = conn.execute("SELECT * FROM phrase WHERE id=?", (identifier,)).fetchone()
    if row is None:
        raise BusinessError("Phrase is not recorded", 404, code="unknown_phrase")
    return row

def target(conn, category, value, station):
    if category == "equipment":
        device = topology.equipment(conn, value)
        if station != device["station"]:
            raise BusinessError("Device alias must be station-scoped", code="unscoped_device")
    elif category == "action" and value not in ACTIONS:
        raise BusinessError("Unrecognized dispatch action", 422, code="unknown_action")
    elif category == "modifier" and value not in MODIFIERS:
        raise BusinessError("Unrecognized procedure modifier", 422, code="unknown_modifier")
    elif category == "negation" and value != "deny":
        raise BusinessError("Negation must map to deny", 422, code="unknown_negation")

def propose(conn, body, role):
    station = body.get("station")
    if station is not None:
        topology.station(conn, topology.label(body, "station"))
    category = topology.label(body, "category")
    if category not in CATEGORY:
        raise BusinessError("Unknown phrase category", 400, code="unknown_category")
    value = topology.label(body, "value")
    target(conn, category, value, station)
    surface = normalize(topology.label(body, "surface", 80))
    if not surface:
        raise BusinessError("Phrase must contain meaningful text", 400, code="empty_phrase")
    clerk = topology.label(body, "clerk")
    live = conn.execute(
        """
        SELECT id FROM phrase
        WHERE station IS ? AND surface=? AND category=? AND retired=0
        """,
        (station, surface, category),
    ).fetchone()
    if live:
        raise BusinessError("Phrase already exists in this station and category", code="duplicate_phrase")
    result = conn.execute(
        """
        INSERT INTO phrase(station,category,surface,target,clerk,recording)
        VALUES (?,?,?,?,?,?)
        """,
        (station, category, surface, value, clerk, topology.label(body, "recording", 100)),
    )
    return dict(entry(conn, result.lastrowid))

def review(conn, body, role):
    item = entry(conn, topology.integer(body, "phrase", 1))
    reviewer = topology.label(body, "reviewer")
    if item["clerk"] == reviewer:
        raise BusinessError("Independent reviewer required", code="self_review")
    if item["retired"] or item["reviewer"]:
        raise BusinessError("Phrase cannot be reviewed in its present state", code="review_closed")
    if topology.label(body, "recording", 100) != item["recording"]:
        raise BusinessError("Recording reference does not match", code="different_recording")
    conn.execute("UPDATE phrase SET reviewer=? WHERE id=?", (reviewer, item["id"]))
    return dict(entry(conn, item["id"]))

def retire(conn, body, role):
    item = entry(conn, topology.integer(body, "phrase", 1))
    reason = topology.label(body, "reason", 140)
    if item["retired"]:
        return dict(item)
    conn.execute(
        "UPDATE phrase SET retired=1, retired_reason=? WHERE id=?",
        (reason, item["id"]),
    )
    return dict(entry(conn, item["id"]))

def pending(conn, body, role):
    area = topology.station(conn, topology.label(body, "station"))
    rows = conn.execute(
        """
        SELECT * FROM phrase
        WHERE (station=? OR station IS NULL) AND reviewer IS NULL AND retired=0
        ORDER BY category,surface,id
        """,
        (area["code"],),
    ).fetchall()
    return [dict(row) for row in rows]


def concordance(conn, body, role):
    area = topology.station(conn, topology.label(body, "station"))
    word = normalize(topology.label(body, "surface", 80))
    rows = conn.execute(
        """
        SELECT phrase.id,phrase.station,phrase.category,phrase.target,
               phrase.recording,phrase.reviewer,phrase.retired,
               count(edition_phrase.edition) as edition_count
        FROM phrase LEFT JOIN edition_phrase ON edition_phrase.phrase=phrase.id
        WHERE (phrase.station=? OR phrase.station IS NULL) AND phrase.surface=?
        GROUP BY phrase.id ORDER BY phrase.id
        """,
        (area["code"], word),
    ).fetchall()
    return {"station": area["code"], "surface": word, "entries": [dict(row) for row in rows]}


def observation_chain(conn, body, role):
    item = entry(conn, topology.integer(body, "phrase", 1))
    siblings = conn.execute(
        """
        SELECT id,category,reviewer,retired,retired_reason FROM phrase
        WHERE station IS ? AND surface=? AND id<>?
        ORDER BY id DESC
        """,
        (item["station"],item["surface"],item["id"]),
    ).fetchall()
    return {"phrase": dict(item), "other_observations": [dict(row) for row in siblings]}
