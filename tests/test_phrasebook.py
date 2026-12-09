"""口令词条验证。"""
from domain import topology, phrasebook, editions, utterance, clearance
from tests.setup_case import Scenario


class PhrasebookTests(Scenario):
    def test_normalizes_punctuation_and_width(self):
        self.assertEqual(phrasebook.normalize("  ＣＵＴ，ＴＷＥＬＶＥ！  "), "cut twelve")
        self.assertEqual(phrasebook.normalize("检查　甲　"),"检查 甲")

    def test_device_synonym_requires_correct_scope(self):
        body = {"station":"RIDGE","category":"equipment","surface":"alternate","value":"R-12","clerk":"c","recording":"f"}
        self.assertEqual(self.rejects(phrasebook.propose,body,409),"unscoped_device")

    def test_word_duplicate_is_normalized(self):
        body = {"category":"action","surface":" ＣＵＴ ","value":"deenergize","clerk":"c","recording":"file"}
        self.assertEqual(self.rejects(phrasebook.propose,body,409),"duplicate_phrase")

    def test_review_checks_actual_recording(self):
        created = phrasebook.propose(self.conn,{"category":"action","surface":"switch off",
                                   "value":"deenergize","clerk":"a","recording":"r1"},"operator")
        review = {"phrase":created["id"],"reviewer":"b","recording":"r2"}
        self.assertEqual(self.rejects(phrasebook.review,review,409),"different_recording")
        self.assertIsNone(phrasebook.entry(self.conn,created["id"])["reviewer"])

    def test_proposal_appears_in_queue_until_reviewed(self):
        new = phrasebook.propose(self.conn,{"category":"modifier","surface":"on radio",
                                "value":"remote","clerk":"c","recording":"log9"},"operator")
        self.assertEqual([row["id"] for row in phrasebook.pending(self.conn,{"station":"RIVER"},"operator")],[new["id"]])
        phrasebook.review(self.conn,{"phrase":new["id"],"reviewer":"d","recording":"log9"},"admin")
        self.assertEqual(phrasebook.pending(self.conn,{"station":"RIVER"},"operator"),[])

    def test_retirement_keeps_existing_audit_evidence(self):
        before = phrasebook.entry(self.conn,1)
        after = phrasebook.retire(self.conn,{"phrase":1,"reason":"wrong report"},"admin")
        self.assertEqual(after["retired"],1)
        self.assertEqual(before["recording"],after["recording"])
        self.assertEqual(after["retired_reason"],"wrong report")


    def test_concordance_counts_actual_published_use(self):
        result = phrasebook.concordance(self.conn, {"station":"RIVER","surface":"ＣＵＴ"}, "operator")
        self.assertEqual(result["surface"], "cut")
        self.assertEqual(len(result["entries"]), 1)
        self.assertEqual(result["entries"][0]["edition_count"], 2)
        self.assertEqual(result["entries"][0]["recording"], "INTAKE-4")

    def test_corrected_concordance_keeps_previous_observation(self):
        phrasebook.retire(self.conn, {"phrase":1,"reason":"wrong asset"}, "admin")
        newer = phrasebook.propose(self.conn, {"station":"RIVER","category":"equipment","surface":"twelve",
                                  "value":"R-13","clerk":"curator","recording":"INTAKE-12"}, "operator")
        chain = phrasebook.observation_chain(self.conn, {"phrase":newer["id"]}, "operator")
        self.assertEqual(chain["other_observations"][0]["retired_reason"], "wrong asset")
        self.assertEqual(chain["phrase"]["target"], "R-13")
