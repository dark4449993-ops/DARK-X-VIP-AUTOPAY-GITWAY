import os
import tempfile
import threading
import unittest

import db
import security
import verifiers
import app
from fastapi.testclient import TestClient
from types import SimpleNamespace


class RegressionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old_db = db.DB_PATH
        db.DB_PATH = os.path.join(self.tmp.name, "test.sqlite3")
        db.init_db()
        self.mid = db.create_merchant("test@example.invalid", "not-a-real-password-hash", "Test Merchant")
        with db.connect() as conn:
            conn.execute("CREATE TABLE IF NOT EXISTS order_display_names (order_id TEXT PRIMARY KEY REFERENCES orders(id), merchant_name TEXT NOT NULL)")
        self.client = TestClient(app.app)

    def tearDown(self):
        self.client.close()
        db.DB_PATH = self.old_db
        self.tmp.cleanup()

    def create_order(self, order_id, provider="razorpay", provider_ref="plink_test", amount=55.25):
        db.create_order({
            "id": order_id, "merchant_id": self.mid, "provider": provider,
            "client_ref": "", "base_amount": amount, "exact_amount": amount,
            "currency": "INR", "note": "test", "customer_name": "", "customer_email": "",
            "upi_uri": "", "source": "test", "created_at": 100, "expires_at": 9999999999,
            "provider_ref": provider_ref,
        })
        return db.get_order(order_id)

    def test_atomic_utr_claim_only_pays_one_order(self):
        self.create_order("ord_one", provider="fampay")
        self.create_order("ord_two", provider="fampay")
        barrier = threading.Barrier(2)
        results = []

        def claim(order_id):
            barrier.wait()
            results.append(db.claim_order(order_id, "UTR123456789012", self.mid, 55.25))

        threads = [threading.Thread(target=claim, args=(oid,)) for oid in ("ord_one", "ord_two")]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=10)
        self.assertEqual(sorted(results), [False, True])
        with db.connect() as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM orders WHERE status='PAID'").fetchone()[0], 1)
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM used_utrs").fetchone()[0], 1)

    def test_callback_rejects_mismatched_amount_and_reference(self):
        order = self.create_order("ord_callback")
        wrong_amount = verifiers.settle_via_callback("razorpay", "plink_test", "pay_12345678", 1.00, order=order)
        wrong_ref = verifiers.settle_via_callback("razorpay", "attacker_ref", "pay_12345678", 55.25, order=order)
        self.assertFalse(wrong_amount.get("duplicate"))
        self.assertIn("amount", wrong_amount["detail"])
        self.assertIn("reference", wrong_ref["detail"])
        self.assertEqual(db.get_order("ord_callback")["status"], "PENDING")

    def test_callback_settles_only_matching_signed_data(self):
        order = self.create_order("ord_valid")
        result = verifiers.settle_via_callback("razorpay", "plink_test", "pay_12345678", 55.25, order=order)
        self.assertEqual(result.get("detail"), "settled")
        self.assertEqual(db.get_order("ord_valid")["status"], "PAID")
        self.assertEqual(db.get_order("ord_valid")["utr"], "pay12345678")

    def test_create_endpoint_rejects_non_object_and_non_finite_amount(self):
        db.create_api_key(self.mid, "regression", "fp_live_regression", "", "")
        headers = {"X-Api-Key": "fp_live_regression"}
        response = self.client.post("/api/v1/order/create", content=b"[]", headers={**headers, "content-type": "application/json"})
        self.assertEqual(response.status_code, 400)
        response = self.client.post("/api/v1/order/create", content=b'{"amount":NaN}', headers={**headers, "content-type": "application/json"})
        self.assertEqual(response.status_code, 400)

    def test_cookie_authenticated_cross_origin_post_is_rejected(self):
        token = security.new_session_token()
        db.create_session(token, self.mid)
        self.client.cookies.set("famgate_session", token)
        response = self.client.post("/logout", headers={"Origin": "https://attacker.invalid"})
        self.assertEqual(response.status_code, 403)

    def test_client_ip_ignores_untrusted_forwarded_header(self):
        request = SimpleNamespace(
            headers={"x-forwarded-for": "203.0.113.77"},
            client=SimpleNamespace(host="10.0.0.8"),
        )
        self.assertEqual(app.client_ip(request), "10.0.0.8")


if __name__ == "__main__":
    unittest.main()
