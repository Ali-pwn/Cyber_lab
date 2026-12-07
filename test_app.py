import json
import os
import tempfile
import unittest

QUESTION_IDS = [
    "t1q1", "t1q2", "t1q3", "t1q4", "t2q1", "t2q2",
    "t3q1", "t3q2", "t3q3", "t4q1", "t4q2", "t4q3",
    "t5q1", "t5q2", "t5q3", "t5q4",
]
answers = {qid: ["test-answer"] for qid in QUESTION_IDS}
answers["t1q4"] = ["2019"]

_test_directory = tempfile.TemporaryDirectory(prefix="usp-cyber-lab-test-")
os.environ["DB_PATH"] = os.path.join(_test_directory.name, "test.db")
os.environ["FLASK_SECRET_KEY"] = "test-only-secret-key-0123456789-abcdef"
os.environ["LAB_ANSWERS_JSON"] = json.dumps(answers)
os.environ["SQLI_FLAG"] = "TEST_SQLI_FLAG"
os.environ["SOC_FLAG"] = "TEST_SOC_FLAG"
os.environ["SESSION_COOKIE_SECURE"] = "false"

import app as lab


class SessionSecurityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        lab.app.config["TESTING"] = True

    def setUp(self):
        lab._RATE_WINDOW.clear()

    def test_progress_and_reset_are_scoped_to_signed_session(self):
        owner = lab.app.test_client()
        other = lab.app.test_client()
        owner_profile = owner.get("/api/progress").get_json()
        other.get("/api/progress")

        solved = owner.post(
            "/api/check",
            json={"username": owner_profile["username"], "qid": "t1q4", "answer": "2019"},
        )
        self.assertTrue(solved.get_json()["ok"])

        other.post("/api/reset", json={"username": owner_profile["username"]})
        self.assertEqual(owner.get("/api/progress").get_json()["ok"], {"t1q4": 100})
        self.assertEqual(other.get("/api/progress").get_json()["ok"], {})

    def test_profile_names_cannot_take_over_an_existing_name(self):
        owner = lab.app.test_client()
        other = lab.app.test_client()
        owner.get("/api/progress")
        other.get("/api/progress")

        self.assertEqual(owner.post("/api/profile", json={"username": "Test Player"}).status_code, 200)
        self.assertEqual(other.post("/api/profile", json={"username": "Test Player"}).status_code, 409)

    def test_flags_come_from_environment_and_forwarded_ip_is_not_trusted_by_default(self):
        client = lab.app.test_client()
        sqli = client.post("/api/sqli", json={"user": "admin' --", "pass": "x"}).get_json()["output"]
        soc = client.post("/api/soc", json={"cmd": "block", "arg": "198.51.100.23"}).get_json()["output"]
        self.assertIn("TEST_SQLI_FLAG", sqli)
        self.assertIn("TEST_SOC_FLAG", soc)

        response = client.get("/", headers={"X-Forwarded-For": "203.0.113.77"})
        response.close()
        self.assertIn("127.0.0.1", lab._RATE_WINDOW)
        self.assertNotIn("203.0.113.77", lab._RATE_WINDOW)

    def test_non_ascii_answers_do_not_break_answer_check(self):
        response = lab.app.test_client().post(
            "/api/check",
            json={"qid": "t1q4", "answer": "é"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.get_json()["ok"])

    def test_only_allowlisted_static_files_are_served(self):
        client = lab.app.test_client()
        stylesheet = client.get("/style.css")
        self.assertEqual(stylesheet.status_code, 200)
        stylesheet.close()
        self.assertEqual(client.get("/app.py").status_code, 404)
        self.assertEqual(client.get("/requirements.txt").status_code, 404)
        self.assertEqual(client.get("/private_answers.example.json").status_code, 404)


if __name__ == "__main__":
    unittest.main()
