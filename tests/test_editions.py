"""词典签发验证。"""
from domain import topology, phrasebook, editions, utterance, clearance
from tests.setup_case import Scenario


class EditionsTests(Scenario):
    def test_station_editions_are_distinct(self):
        river = editions.current(self.conn,"RIVER")
        ridge = editions.current(self.conn,"RIDGE")
        self.assertNotEqual(river["id"],ridge["id"])
        self.assertNotEqual(river["digest"],ridge["digest"])

    def test_no_cross_station_phrase(self):
        draft = editions.open_draft(self.conn,{"station":"RIVER","note":"new"},"operator")
        self.assertEqual(self.rejects(editions.attach,{"edition":draft["id"],"phrase":2},409),"phrase_scope")
        self.assertEqual(editions.rows(self.conn,draft["id"]),[])

    def test_draft_needs_action_and_negation(self):
        draft = editions.open_draft(self.conn,{"station":"RIVER","note":"partial"},"operator")
        editions.attach(self.conn,{"edition":draft["id"],"phrase":1},"operator")
        self.assertEqual(self.rejects(editions.publish,{"edition":draft["id"],"issuer":"director"},422),"missing_coverage")
        self.assertEqual(editions.current(self.conn,"RIVER")["id"],1)

    def test_publication_prevents_competing_parent(self):
        drafts = [editions.open_draft(self.conn,{"station":"RIVER","note":note},"operator") for note in ("one","two")]
        for draft in drafts:
            for phrase in (1,4,7):
                editions.attach(self.conn,{"edition":draft["id"],"phrase":phrase},"operator")
        one,two = drafts
        published = editions.publish(self.conn,{"edition":one["id"],"issuer":"director"},"admin")
        self.assertEqual(published["parent"],1)
        self.assertEqual(self.rejects(editions.publish,{"edition":two["id"],"issuer":"director"},409),"stale_parent")

    def test_published_edition_is_immutable(self):
        self.assertEqual(self.rejects(editions.attach,{"edition":1,"phrase":1},409),"immutable_edition")
        self.assertTrue(editions.inspect(self.conn,{"edition":1},"viewer")["active"])

    def test_unverified_proposal_cannot_enter_edition(self):
        draft = editions.open_draft(self.conn,{"station":"RIVER","note":"new"},"operator")
        item = phrasebook.propose(self.conn,{"category":"modifier","surface":"standby",
                                 "value":"remote","clerk":"desk","recording":"file"},"operator")
        self.assertEqual(self.rejects(editions.attach,{"edition":draft["id"],"phrase":item["id"]},409),
                         "phrase_unapproved")


    def test_compare_shows_removed_phrases_and_parent(self):
        draft = editions.open_draft(self.conn, {"station":"RIVER","note":"reduced"}, "operator")
        for identifier in (1, 4, 7):
            editions.attach(self.conn, {"edition":draft["id"],"phrase":identifier}, "operator")
        result = editions.compare(self.conn, {"from":1,"to":draft["id"]}, "operator")
        self.assertIn(8, result["remove"])
        self.assertEqual(result["candidate_parent"], 1)
        self.assertEqual(result["add"], [])

    def test_timeline_keeps_draft_off_active_pointer(self):
        draft = editions.open_draft(self.conn, {"station":"RIVER","note":"work order"}, "operator")
        history = editions.timeline(self.conn, {"station":"RIVER"}, "operator")
        self.assertEqual(history["active"], 1)
        self.assertEqual(history["editions"][0]["id"], draft["id"])
        self.assertIsNone(history["editions"][0]["issued_by"])
