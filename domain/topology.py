"""设备台账及调度作用范围。"""
from runtime.errors import BusinessError

def label(body, field, maximum=60):
    raw = body.get(field)
    if not isinstance(raw, str) or not raw.strip() or len(raw.strip()) > maximum:
        raise BusinessError(f"{field} must be nonempty text", 400, code="invalid_field")
    return raw.strip()

def integer(body, field, minimum=0):
    value = body.get(field)
    if type(value) is not int or value < minimum:
        raise BusinessError(f"{field} must be an integer >= {minimum}", 400, code="invalid_field")
    return value

def station(conn, code):
    row = conn.execute("SELECT * FROM station WHERE code=?", (code,)).fetchone()
    if row is None:
        raise BusinessError("Station is not registered", 404, code="unknown_station")
    return row

def equipment(conn, code):
    row = conn.execute("SELECT * FROM equipment WHERE code=?", (code,)).fetchone()
    if row is None:
        raise BusinessError("Equipment is not registered", 404, code="unknown_equipment")
    return row

def add_station(conn, body, role):
    code = label(body, "code")
    name = label(body, "name")
    district = label(body, "district")
    conn.execute(
        "INSERT INTO station(code,name,district) VALUES (?,?,?)",
        (code, name, district),
    )
    return dict(station(conn, code))

def add_equipment(conn, body, role):
    code = label(body, "code")
    area = station(conn, label(body, "station"))
    circuit = label(body, "circuit")
    if area["dispatchable"] != 1:
        raise BusinessError("Station is outside dispatch", code="station_unavailable")
    conn.execute(
        "INSERT INTO equipment(code, station, circuit, voltage) VALUES (?,?,?,?)",
        (code, area["code"], circuit, integer(body, "voltage", 1)),
    )
    return dict(equipment(conn, code))

def hold(conn, body, role):
    asset = equipment(conn, label(body, "equipment"))
    expected = integer(body, "revision", 1)
    reason = label(body, "reason", 120)
    if asset["revision"] != expected:
        raise BusinessError("Equipment changed", code="equipment_revision")
    if asset["station"] != label(body, "station"):
        raise BusinessError("Equipment is outside the confirmed station", code="scope_mismatch")
    conn.execute(
        "INSERT INTO isolation(equipment, placed_at_revision, reason) VALUES (?,?,?)",
        (asset["code"], expected + 1, reason),
    )
    conn.execute("UPDATE equipment SET revision=revision+1 WHERE code=?", (asset["code"],))
    return dict(equipment(conn, asset["code"]))

def release(conn, body, role):
    asset = equipment(conn, label(body, "equipment"))
    expected = integer(body, "revision", 1)
    if asset["revision"] != expected:
        raise BusinessError("Equipment changed", code="equipment_revision")
    changed = conn.execute(
        "UPDATE isolation SET released_at_revision=? WHERE equipment=? AND released_at_revision IS NULL",
        (expected + 1, asset["code"]),
    ).rowcount
    if changed != 1:
        raise BusinessError("No live isolation tag", code="missing_isolation")
    conn.execute("UPDATE equipment SET revision=revision+1 WHERE code=?", (asset["code"],))
    return dict(equipment(conn, asset["code"]))

def live_isolation(conn, code):
    return conn.execute(
        "SELECT reason,placed_at_revision FROM isolation WHERE equipment=? AND released_at_revision IS NULL",
        (code,),
    ).fetchone()

def inspect(conn, body, role):
    area = station(conn, label(body, "station"))
    assets = conn.execute(
        """
        SELECT e.code,e.circuit,e.voltage,e.revision,i.reason
        FROM equipment e LEFT JOIN isolation i
          ON i.equipment=e.code AND i.released_at_revision IS NULL
        WHERE e.station=?
        ORDER BY e.code
        """,
        (area["code"],),
    ).fetchall()
    return {"station": dict(area), "equipment": [dict(row) for row in assets]}


def retire_station(conn, body, role):
    area = station(conn, label(body, "station"))
    live = conn.execute(
        """
        SELECT i.equipment FROM equipment e JOIN current_isolation i ON i.equipment=e.code
        WHERE e.station=? ORDER BY i.equipment
        """,
        (area["code"],),
    ).fetchall()
    if live:
        result = [row["equipment"] for row in live]
        raise BusinessError(f"Release live tags before retirement: {result}", code="station_has_isolation")
    conn.execute("UPDATE station SET dispatchable=0 WHERE code=?", (area["code"],))
    return dict(station(conn, area["code"]))


def tag_history(conn, body, role):
    assert_asset = equipment(conn, label(body, "equipment"))
    events = conn.execute(
        """
        SELECT placed_at_revision,released_at_revision,reason
        FROM isolation WHERE equipment=? ORDER BY placed_at_revision DESC
        """,
        (assert_asset["code"],),
    )
    return {"equipment": assert_asset["code"], "tags": [dict(row) for row in events]}
