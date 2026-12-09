"""载入现场样例并在独立数据库重放业务。"""
import json
from pathlib import Path

from domain import topology, phrasebook, editions, utterance, clearance
from runtime import dispatch
from runtime.errors import BusinessError

DATA = Path(__file__).resolve().parents[1] / "fixtures" / "dispatch-words.json"

def samples():
    return json.loads(DATA.read_text(encoding="utf-8"))


def seed(conn):
    existing = editions.current(conn, "RIVER")
    if existing:
        return {"station": "RIVER", "initial_edition": 1}
    data = samples()
    for row in data["stations"]:
        topology.add_station(conn, row, "admin")
    for row in data["equipment"]:
        topology.add_equipment(conn, row, "admin")
    catalog = []
    for surface, category, value, station in data["phrases"]:
        request = dict(surface=surface, category=category, value=value, station=station,
                       clerk="call-desk", recording=f"INTAKE-{len(catalog)+1}")
        item = phrasebook.propose(conn, request, "operator")
        phrasebook.review(conn, {"phrase": item["id"], "recording": request["recording"],
                                 "reviewer": "review-desk"}, "admin")
        catalog.append(item)
    for area in data["stations"]:
        draft = editions.open_draft(conn, {"station": area["code"], "note": "Initial call log"}, "operator")
        for item in catalog:
            if item["station"] in (None, area["code"]):
                editions.attach(conn, {"edition": draft["id"], "phrase": item["id"]}, "operator")
        editions.publish(conn, {"edition": draft["id"], "issuer": "revision-chair"}, "admin")
    return {"station": "RIVER", "initial_edition": 1}

def demo(conn):
    data = samples()
    proposed = clearance.propose(conn, data["sample"], "operator")
    signed = clearance.sign(conn, {"token": proposed["token"], "controller":"night-controller"}, "admin")
    dirty = utterance.rewrite(conn, data["dirty"], "operator")
    topology.hold(conn, {"equipment":"R-12","station":"RIVER","revision":1,"reason":"field crew present"}, "operator")
    stale = clearance.inspect(conn, {"token": signed["token"]}, "operator")
    return {"signed": signed, "dirty_call": dirty, "stale": stale}
