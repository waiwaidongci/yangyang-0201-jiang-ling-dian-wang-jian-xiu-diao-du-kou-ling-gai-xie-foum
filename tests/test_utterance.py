"""口语消歧验证。"""
from domain import topology, phrasebook, editions, utterance, clearance
from tests.setup_case import Scenario


class UtteranceTests(Scenario):
    def test_extracts_current_edition_and_device(self):
        value = utterance.rewrite(self.conn,self.data["sample"],"viewer")
        self.assertEqual(value["equipment"],["R-12"])
        self.assertEqual(value["actions"],["deenergize"])
        self.assertEqual(value["modifiers"],["onsite"])
        self.assertEqual(value["digest"],editions.current(self.conn,"RIVER")["digest"])

    def test_negated_action_does_not_become_an_order(self):
        value = utterance.rewrite(self.conn,{"station":"RIVER","utterance":"never cut twelve"},"viewer")
        self.assertEqual(value["status"],"clarify")
        self.assertEqual(value["actions"],[])
        self.assertEqual(value["denied"],["deenergize"])

    def test_dirty_unmapped_text_is_kept_for_review(self):
        value = utterance.rewrite(self.conn,self.data["dirty"],"operator")
        self.assertIn("equipment_ambiguous",value["problems"])
        self.assertIn("unknown",value["unknown"])
        history = utterance.history(self.conn,{"station":"RIVER","limit":1},"operator")
        self.assertEqual(history[0]["id"],value["call"])
        self.assertEqual(history[0]["status"],"clarify")

    def test_long_match_selects_correct_north_device(self):
        value = utterance.rewrite(self.conn,{"station":"RIDGE","utterance":"cut twelve north"},"viewer")
        self.assertEqual(value["equipment"],["N-12"])
        self.assertEqual(value["status"],"parsed")

    def test_old_withdrawn_word_is_reported(self):
        phrasebook.retire(self.conn,{"phrase":1,"reason":"crew reached wrong device"},"admin")
        value = utterance.rewrite(self.conn,self.data["sample"],"viewer")
        self.assertIn("withdrawn_phrase",value["problems"])
        self.assertIn("twelve",value["withdrawn"])

    def test_substring_does_not_trigger_action(self):
        value = utterance.rewrite(self.conn,{"station":"RIVER","utterance":"shortcut twelve"},"viewer")
        self.assertEqual(value["actions"],[])
        self.assertEqual(value["unknown"],["shortcut"])


    def test_clarifications_indicate_dictionary_that_was_used(self):
        dirty = utterance.rewrite(self.conn, self.data["dirty"], "viewer")
        draft = editions.open_draft(self.conn, {"station":"RIVER","note":"revised"}, "operator")
        for identifier in (1, 4, 7):
            editions.attach(self.conn, {"edition":draft["id"],"phrase":identifier}, "operator")
        editions.publish(self.conn, {"edition":draft["id"],"issuer":"controller"}, "admin")
        queue = utterance.clarification_queue(self.conn, {"station":"RIVER"}, "operator")
        self.assertEqual(queue["calls"][0]["id"], dirty["call"])
        self.assertFalse(queue["calls"][0]["current_dictionary"])
