"""线路台账验证。"""
from domain import topology, phrasebook, editions, utterance, clearance
from tests.setup_case import Scenario


class TopologyTests(Scenario):
    def test_station_devices_are_scoped(self):
        result = topology.inspect(self.conn, {"station":"RIVER"}, "viewer")
        self.assertEqual(result["station"]["district"], "南岸")
        self.assertEqual([row["code"] for row in result["equipment"]], ["R-12","R-13"])

    def test_unknown_station_denies_ingest(self):
        request = {"code":"X-12","station":"X","circuit":"wrong","voltage":10}
        self.assertEqual(self.rejects(topology.add_equipment,request,404), "unknown_station")
        self.assertEqual(self.conn.execute("SELECT count(*) FROM equipment").fetchone()[0],3)

    def test_isolation_increments_equipment_revision(self):
        entry = topology.hold(self.conn, {"equipment":"R-12","station":"RIVER","revision":1,"reason":"crew"}, "operator")
        self.assertEqual(entry["revision"],2)
        self.assertEqual(topology.live_isolation(self.conn,"R-12")["reason"],"crew")

    def test_isolation_refuses_wrong_station(self):
        request = {"equipment":"N-12","station":"RIVER","revision":1,"reason":"crew"}
        self.assertEqual(self.rejects(topology.hold,request,409), "scope_mismatch")
        self.assertIsNone(topology.live_isolation(self.conn,"N-12"))

    def test_old_revision_cannot_release_tag(self):
        topology.hold(self.conn,{"equipment":"R-12","station":"RIVER","revision":1,"reason":"crew"},"operator")
        self.assertEqual(self.rejects(topology.release,{"equipment":"R-12","revision":1},409),"equipment_revision")
        self.assertIsNotNone(topology.live_isolation(self.conn,"R-12"))
        released = topology.release(self.conn,{"equipment":"R-12","revision":2},"operator")
        self.assertEqual(released["revision"],3)
        self.assertIsNone(topology.live_isolation(self.conn,"R-12"))

    def test_rejects_boolean_voltage(self):
        request = {"code":"R-14","station":"RIVER","circuit":"fourteen","voltage":True}
        self.assertEqual(self.rejects(topology.add_equipment,request,400),"invalid_field")
        self.assertEqual(self.conn.execute("SELECT count(*) FROM equipment").fetchone()[0],3)


    def test_decommissioned_station_cannot_enroll_new_asset(self):
        area = topology.retire_station(self.conn, {"station":"RIDGE"}, "admin")
        self.assertEqual(area["dispatchable"], 0)
        body = {"code":"N-21","station":"RIDGE","circuit":"21","voltage":10}
        self.assertEqual(self.rejects(topology.add_equipment, body, 409), "station_unavailable")

    def test_retirement_preserves_an_existing_isolation(self):
        request = {"equipment":"R-12","station":"RIVER","revision":1,"reason":"crew"}
        topology.hold(self.conn, request, "operator")
        self.assertEqual(self.rejects(topology.retire_station, {"station":"RIVER"}, 409),
                         "station_has_isolation")
        entry = topology.tag_history(self.conn, {"equipment":"R-12"}, "operator")
        self.assertEqual(entry["tags"], [{"placed_at_revision":2,"released_at_revision":None,"reason":"crew"}])
