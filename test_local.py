import os, tempfile, unittest
os.environ["DATABASE_PATH"] = os.path.join(tempfile.gettempdir(), "f1v2_test_db.sqlite3")
os.environ["ADMIN_PASSWORD"] = "StrongAdminPass123!"
from app import app

class ApiSmokeTest(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def test_health(self):
        self.assertEqual(self.client.get("/health").status_code, 200)

    def test_register_and_admin_directory(self):
        r = self.client.post("/api/register", json={
            "name": "Test Driver", "phone": "0771234567",
            "password": "DriverPass123", "referral": ""
        })
        self.assertEqual(r.status_code, 200, r.get_json())
        token = r.get_json()["token"]
        headers = {"Authorization": "Bearer " + token}
        self.assertEqual(self.client.get("/api/me", headers=headers).status_code, 200)
        self.assertEqual(self.client.put("/api/state", headers=headers, json={"state":{"balance":500}}).status_code, 200)

if __name__ == "__main__":
    unittest.main()
