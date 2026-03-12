import tempfile
import unittest
from pathlib import Path

from police_tracking import TrackingSystem


class TrackingSystemTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Path(self.tmp.name) / "store.json"
        self.system = TrackingSystem(self.store)
        self.system.init_store()

    def tearDown(self):
        self.tmp.cleanup()

    def test_create_and_list_case(self):
        case_id = self.system.add_case("Cambriolage", "Rue des Fleurs")
        cases = self.system.list_cases()

        self.assertEqual(len(cases), 1)
        self.assertEqual(cases[0]["case_id"], case_id)
        self.assertEqual(cases[0]["status"], "ouvert")


    def test_share_link_and_import(self):
        case_id = self.system.add_case("Vol", "Centre-ville")
        link = self.system.create_share_link(case_id, recipient="Brigade B", expires_hours=2)

        receiver_store = Path(self.tmp.name) / "receiver.json"
        receiver = TrackingSystem(receiver_store)
        receiver.init_store()
        imported_id = receiver.import_shared_case(link)

        cases = receiver.list_cases()
        self.assertEqual(len(cases), 1)
        self.assertEqual(cases[0]["case_id"], imported_id)
        self.assertEqual(cases[0]["title"], "Vol")

    def test_reject_expired_link(self):
        case_id = self.system.add_case("Fraude", "Secteur sud")
        link = self.system.create_share_link(case_id, recipient="Brigade C", expires_hours=1)

        import base64
        import json
        prefix = "track://share/"
        payload = json.loads(base64.urlsafe_b64decode(link[len(prefix):].encode("utf-8")).decode("utf-8"))
        payload["expires_at"] = "2000-01-01T00:00:00+00:00"
        expired_link = prefix + base64.urlsafe_b64encode(json.dumps(payload).encode("utf-8")).decode("utf-8")

        with self.assertRaises(ValueError):
            self.system.import_shared_case(expired_link)

    def test_assign_update_and_note(self):
        case_id = self.system.add_case("Agression", "Place centrale")
        self.system.assign_officer(case_id, "AGT-001", "Lt Dupont")
        self.system.update_status(case_id, "en_cours")
        self.system.add_note(case_id, "Premiers constats établis")

        case = self.system.list_cases()[0]
        self.assertEqual(case["assigned_officer"]["officer_id"], "AGT-001")
        self.assertEqual(case["status"], "en_cours")
        self.assertEqual(len(case["notes"]), 1)

        audit = self.system.audit_log()
        actions = [event["action"] for event in audit]
        self.assertEqual(actions, ["create_case", "assign_officer", "update_status", "add_note"])


if __name__ == "__main__":
    unittest.main()
