"""检修意图回执验证。"""
from domain import topology, phrasebook, editions, utterance, clearance
from tests.setup_case import Scenario


class ClearanceTests(Scenario):
    def test_signature_records_edition_and_controller(self):
        value = clearance.propose(self.conn,self.data["sample"],"operator")
        signed = clearance.sign(self.conn,{"token":value["token"],"controller":"lian"},"admin")
        self.assertEqual(signed["edition"],1)
        self.assertEqual(signed["signed_by"],"lian")
        self.assertEqual(signed["equipment_revision"],1)
        self.assertEqual(self.conn.execute("SELECT decision FROM clearance_log").fetchone()[0],"signed")

    def test_signing_rechecks_equipment_state(self):
        value = clearance.propose(self.conn,self.data["sample"],"operator")
        topology.hold(self.conn,{"equipment":"R-12","station":"RIVER","revision":1,"reason":"crew"},"operator")
        query = {"token":value["token"],"controller":"lian"}
        self.assertEqual(self.rejects(clearance.sign,query,409),"equipment_changed")
        self.assertEqual(clearance.inspect(self.conn,query,"operator")["status"],"stale")

    def test_live_isolation_blocks_restore(self):
        topology.hold(self.conn,{"equipment":"R-12","station":"RIVER","revision":1,"reason":"crew"},"operator")
        value = clearance.propose(self.conn,{**self.data["sample"],"utterance":"restore twelve"},"operator")
        self.assertEqual(value["cause"],"isolation_active")
        self.assertEqual(self.conn.execute("SELECT count(*) FROM clearance").fetchone()[0],0)

    def test_refuses_signing_by_dispatcher(self):
        value = clearance.propose(self.conn,self.data["sample"],"operator")
        self.assertEqual(self.rejects(clearance.sign,{"token":value["token"],"controller":"greta"},409),"self_sign")
        self.assertEqual(clearance.inspect(self.conn,{"token":value["token"]},"operator")["status"],"proposed")

    def test_withdrawal_moves_intent_to_blocked_queue(self):
        value = clearance.propose(self.conn,self.data["sample"],"operator")
        phrasebook.retire(self.conn,{"phrase":1,"reason":"bad evidence"},"admin")
        queue = clearance.review_queue(self.conn,{"station":"RIVER"},"operator")
        self.assertEqual(queue["signable"],[])
        self.assertEqual(queue["blocked"][0]["token"],value["token"])
        self.assertEqual(queue["blocked"][0]["cause"],"dictionary_has_withdrawal")

    def test_new_edition_invalidates_previous_intent(self):
        value = clearance.propose(self.conn,self.data["sample"],"operator")
        draft = editions.open_draft(self.conn,{"station":"RIVER","note":"new cycle"},"operator")
        for phrase_id in (1,4,7):
            editions.attach(self.conn,{"edition":draft["id"],"phrase":phrase_id},"operator")
        editions.publish(self.conn,{"edition":draft["id"],"issuer":"chair"},"admin")
        self.assertEqual(clearance.inspect(self.conn,{"token":value["token"]},"operator")["cause"],"dictionary_changed")


    def test_reference_lookup_preserves_recording_phrase(self):
        proposal = clearance.propose(self.conn, self.data["sample"], "operator")
        response = clearance.by_reference(self.conn, {"reference":proposal["reference"]}, "operator")
        self.assertEqual(response["evidence"]["utterance"], self.data["sample"]["utterance"])
        self.assertEqual(response["evidence"]["dictionary_digest"], editions.current(self.conn, "RIVER")["digest"])
        self.assertEqual(response["intent"]["token"], proposal["token"])

    def test_retraction_leaves_original_transcript_available(self):
        proposal = clearance.propose(self.conn, self.data["sample"], "operator")
        response = clearance.takeback(self.conn, {"token":proposal["token"],"dispatcher":"greta"}, "operator")
        history = utterance.history(self.conn, {"station":"RIVER","limit":1}, "operator")
        self.assertEqual(response["state"], "retracted")
        self.assertEqual(history[0]["id"], response["call"])
        self.assertEqual(self.rejects(clearance.inspect, {"token":proposal["token"]}, 404), "unknown_intent")
