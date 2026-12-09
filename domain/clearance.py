"""生成并核签纸面检修意图，保留每次检查依赖的版本。"""
import json
from hashlib import sha256

from domain import editions, topology, utterance
from runtime.errors import BusinessError

def record(conn, token):
    row = conn.execute("SELECT * FROM clearance WHERE token=?", (token,)).fetchone()
    if row is None:
        raise BusinessError("No such dispatch intent", 404, code="unknown_intent")
    return row

def conditions(conn, item):
    if not topology.station(conn, item["station"])["dispatchable"]:
        return "station_unavailable"
    edition = editions.current(conn, item["station"])
    if not edition or edition["id"] != item["edition"]:
        return "dictionary_changed"
    retired_count = conn.execute(
        """
        SELECT count(*) FROM phrase p JOIN edition_phrase ep ON ep.phrase=p.id
        WHERE ep.edition=? AND p.retired=1
        """,
        (item["edition"],),
    ).fetchone()[0]
    if retired_count:
        return "dictionary_has_withdrawal"
    asset = topology.equipment(conn, item["equipment"])
    if asset["revision"] != item["equipment_revision"]:
        return "equipment_changed"
    if item["action"] == "energize" and topology.live_isolation(conn, item["equipment"]):
        return "isolation_active"
    return None

def propose(conn, body, role):
    result = utterance.rewrite(conn, body, role)
    if result["status"] == "clarify":
        return result
    operator = topology.label(body, "dispatcher")
    reference = topology.label(body, "reference")
    values = (result["station"], result["edition"], result["equipment"][0],
              result["equipment_revision"], result["actions"][0])
    evidence = dict(zip(("station","edition","equipment","equipment_revision","action"), values))
    reason = conditions(conn, evidence)
    if reason:
        return {**result, "status": "blocked", "cause": reason}
    token = sha256(f"{result['call']}:{reference}:{operator}".encode()).hexdigest()[:24]
    conn.execute(
        """
        INSERT INTO clearance(token,reference,call,station,edition,equipment,equipment_revision,
                              action,modifiers,dispatcher)
        VALUES (?,?,?,?,?,?,?,?,?,?)
        """,
        (token, reference, result["call"], *values, json.dumps(result["modifiers"]), operator),
    )
    return dict(record(conn, token))

def sign(conn, body, role):
    row = record(conn, topology.label(body, "token"))
    verifier = topology.label(body, "controller")
    if row["signed_by"] is not None:
        raise BusinessError("Dispatch intent already signed", code="already_signed")
    if row["dispatcher"] == verifier:
        raise BusinessError("Control review must be independent", code="self_sign")
    cause = conditions(conn, row)
    if cause:
        raise BusinessError("Dispatch intent needs another validation", code=cause)
    conn.execute("UPDATE clearance SET signed_by=? WHERE token=?", (verifier, row["token"]))
    conn.execute("INSERT INTO clearance_log(token,actor,decision) VALUES (?,?,'signed')",
                 (row["token"], verifier))
    return dict(record(conn, row["token"]))

def inspect(conn, body, role):
    row = record(conn, topology.label(body, "token"))
    cause = conditions(conn, row)
    status = "stale" if cause else "signed" if row["signed_by"] else "proposed"
    return {**dict(row), "status": status, "cause": cause}

def review_queue(conn, body, role):
    area = topology.station(conn, topology.label(body, "station"))
    rows = conn.execute(
        "SELECT * FROM open_clearances WHERE station=? ORDER BY call", (area["code"],),
    ).fetchall()
    response = {"station": area["code"], "signable": [], "blocked": []}
    for row in rows:
        cause = conditions(conn, row)
        response["blocked" if cause else "signable"].append(
            {"token": row["token"], "reference": row["reference"], "cause": cause},
        )
    return response


def by_reference(conn, body, role):
    reference = topology.label(body, "reference")
    row = conn.execute(
        """
        SELECT c.token,p.utterance,p.operator,e.change_note,e.digest
        FROM clearance c JOIN call_parse p ON p.id=c.call
        JOIN edition e ON e.id=c.edition
        WHERE c.reference=?
        """,
        (reference,),
    ).fetchone()
    if row is None:
        raise BusinessError("No intent for requested work reference", 404, code="unknown_reference")
    intent = inspect(conn, {"token": row["token"]}, role)
    evidence = {"utterance": row["utterance"], "operator_role": row["operator"],
                "dictionary_note": row["change_note"], "dictionary_digest": row["digest"]}
    return {"intent": intent, "evidence": evidence}


def takeback(conn, body, role):
    item = record(conn, topology.label(body, "token"))
    if item["signed_by"] is not None:
        raise BusinessError("Use supervisor correction for a signed intent", code="signed_intent")
    initiator = topology.label(body, "dispatcher")
    if item["dispatcher"] != initiator:
        raise BusinessError("Only the requester can retract the draft", 403, code="not_requester")
    conn.execute("DELETE FROM clearance WHERE token=?", (item["token"],))
    return {"state": "retracted", "reference": item["reference"], "call": item["call"]}
