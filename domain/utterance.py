"""把来电口语归一为显式的站区、设备、动作和操作限定。"""
from collections import defaultdict
import re

from domain import editions, phrasebook, topology
from runtime.errors import BusinessError

STOPWORDS = frozenset({"please", "now", "today", "then", "请", "马上", "先", "再"})
CLAUSE = re.compile(r"[,;，；.!。！？!?]+")

def joined_match(text, cursor, pattern):
    stop = cursor + len(pattern)
    if text[cursor:stop] != pattern:
        return False
    if pattern[0].isascii() and pattern[0].isalnum() and cursor and text[cursor-1].isalnum():
        return False
    if pattern[-1].isascii() and pattern[-1].isalnum() and stop < len(text) and text[stop].isalnum():
        return False
    return True

def parse(text, phrases):
    grouped = defaultdict(list)
    for phrase in phrases:
        grouped[phrase["surface"][0]].append(phrase)
    for rules in grouped.values():
        rules.sort(key=lambda row: (-len(row["surface"]), row["id"]))
    for raw_clause in CLAUSE.split(text):
        clause = phrasebook.normalize(raw_clause)
        tokens = []
        residue = []
        offset = 0
        while offset < len(clause):
            if clause[offset].isspace():
                offset += 1
                continue
            hit = next((p for p in grouped.get(clause[offset], ())
                        if joined_match(clause, offset, p["surface"])), None)
            if hit:
                tokens.append(hit)
                offset += len(hit["surface"])
                continue
            tail = re.match(r"[A-Za-z0-9-]+", clause[offset:])
            word = tail[0] if tail else clause[offset]
            if word not in STOPWORDS:
                residue.append(word)
            offset += len(word)
        if tokens or residue:
            yield tokens, residue

def extract(clauses):
    targets = set()
    actions = set()
    denied = set()
    modifiers = set()
    unknown = []
    withdrawn = []
    for tokens, residue in clauses:
        unknown.extend(residue)
        negated = False
        for token in tokens:
            if token["retired"]:
                withdrawn.append(token["surface"])
                continue
            category, value = token["category"], token["target"]
            if category == "negation":
                negated = True
            elif category == "action":
                (denied if negated else actions).add(value)
                negated = False
            elif category == "equipment":
                targets.add(value)
            else:
                modifiers.add(value)
        if negated:
            unknown.append("unbound_negation")
    return targets, actions, denied, modifiers, unknown, withdrawn

def rewrite(conn, body, role):
    area = topology.station(conn, topology.label(body, "station"))
    if not area["dispatchable"]:
        raise BusinessError("Station is retired", 422, code="station_unavailable")
    phrase_text = topology.label(body, "utterance", 360)
    edition = editions.current(conn, area["code"])
    if not edition:
        raise BusinessError("Station has no issued dictionary", 503, code="dictionary_unavailable")
    targets, actions, denied, modifiers, unknown, withdrawn = extract(
        parse(phrase_text, editions.rows(conn, edition["id"]))
    )
    problems = []
    if len(targets) != 1:
        problems.append("equipment_ambiguous" if targets else "equipment_missing")
    if len(actions) != 1:
        problems.append("action_ambiguous" if len(actions) > 1 else "action_missing")
    if denied & actions:
        problems.append("negation_conflict")
    if unknown:
        problems.append("unmapped_words")
    if withdrawn:
        problems.append("withdrawn_phrase")
    base = {"station": area["code"], "edition": edition["id"], "digest": edition["digest"],
            "equipment": sorted(targets), "actions": sorted(actions), "denied": sorted(denied),
            "modifiers": sorted(modifiers), "unknown": unknown, "withdrawn": withdrawn,
            "status": "clarify" if problems else "parsed", "problems": problems}
    if len(targets) == 1:
        base["equipment_revision"] = topology.equipment(conn, next(iter(targets)))["revision"]
    cursor = conn.execute(
        """
        INSERT INTO call_parse(station,edition,utterance,status,operator)
        VALUES (?,?,?,?,?)
        """,
        (area["code"], edition["id"], phrase_text, base["status"], role),
    )
    return {**base, "call": cursor.lastrowid}

def history(conn, body, role):
    area = topology.station(conn, topology.label(body, "station"))
    limit = min(100, topology.integer(body, "limit", 1))
    prior = conn.execute(
        """
        SELECT id,edition,utterance,status FROM call_parse
        WHERE station=? ORDER BY id DESC LIMIT ?
        """,
        (area["code"], limit),
    ).fetchall()
    return [dict(row) for row in prior]


def clarification_queue(conn, body, role):
    area = topology.station(conn, topology.label(body, "station"))
    edition = editions.current(conn, area["code"])
    records = conn.execute(
        """
        SELECT p.id,p.edition,p.utterance,e.digest
        FROM open_clarifications p JOIN edition e ON p.edition=e.id
        WHERE p.station=? ORDER BY p.id DESC LIMIT 75
        """,
        (area["code"],),
    )
    return {"station": area["code"], "calls": [
        {**dict(row), "current_dictionary": bool(edition and edition["id"] == row["edition"])}
        for row in records
    ]}
