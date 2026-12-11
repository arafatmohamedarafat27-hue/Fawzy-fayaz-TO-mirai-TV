import os
import tempfile
import unittest

from fastapi.testclient import TestClient


class MiraiTVFullStackTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        cls.tmp.close()
        os.environ["MIRAI_DB_PATH"] = cls.tmp.name
        os.environ["MIRAI_SECRET_KEY"] = "test-mirai-tv-secret-key-2026"

        from backend.app import app
        from backend.auth import hash_password
        from backend.db import get_conn, init_db

        init_db(cls.tmp.name)
        conn = get_conn(cls.tmp.name)
        roles = {r["name"]: r["id"] for r in conn.execute("SELECT id, name FROM Roles").fetchall()}
        conn.execute(
            "INSERT INTO Users (username, full_name, password_hash, role_id) VALUES (?, ?, ?, ?)",
            ("superadmin", "مدير البث العام", hash_password("MiraiSuper#2026"), roles["Super Admin"]),
        )
        conn.execute(
            "INSERT INTO Users (username, full_name, password_hash, role_id) VALUES (?, ?, ?, ?)",
            ("supervisor", "مشرف التوكاتسو", hash_password("MiraiEdu#2026"), roles["Educational Supervisor"]),
        )
        conn.commit()
        conn.close()
        cls.client = TestClient(app)

    @classmethod
    def tearDownClass(cls):
        if os.path.exists(cls.tmp.name):
            os.remove(cls.tmp.name)

    def _login(self, username: str, password: str) -> str:
        res = self.client.post("/api/auth/login", json={"username": username, "password": password})
        self.assertEqual(res.status_code, 200)
        return res.json()["token"]

    def test_01_all_22_tables_exist_and_12_channels_seeded(self):
        from backend.db import get_conn

        conn = get_conn(self.tmp.name)
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        expected = {
            "Users", "Roles", "Schools", "Classes", "Channels", "Programs", "Episodes",
            "Presenters", "Skills", "EducationalValues", "TokkatsuCategories", "LiveStreams",
            "BroadcastSchedules", "Intros", "Interstitials", "TickerSettings", "MediaFiles",
            "Favorites", "WatchHistory", "Analytics", "SiteSettings", "AuditLogs",
        }
        self.assertTrue(expected.issubset(tables), f"Missing tables: {expected - tables}")
        ch_count = conn.execute("SELECT COUNT(*) FROM Channels").fetchone()[0]
        self.assertEqual(ch_count, 12)
        conn.close()

    def test_02_unauthorized_admin_access_blocked(self):
        res = self.client.get("/api/admin/dashboard")
        self.assertEqual(res.status_code, 401)
        res_bad = self.client.post("/api/auth/login", json={"username": "superadmin", "password": "wrongpassword"})
        self.assertEqual(res_bad.status_code, 401)

    def test_03_rbac_enforced_server_side(self):
        sup_token = self._login("supervisor", "MiraiEdu#2026")
        headers = {"Authorization": f"Bearer {sup_token}"}
        # In Sole Developer Mode (default), non-Super-Admin is strictly blocked (403) from dashboard & mutations
        self.assertEqual(self.client.get("/api/admin/dashboard", headers=headers).status_code, 403)
        # Educational Supervisor CANNOT create/delete channels or manage users
        res_ch = self.client.post(
            "/api/admin/channels",
            headers=headers,
            json={"channel_number": 99, "name": "قناة غير مصرحة"},
        )
        self.assertEqual(res_ch.status_code, 403)
        res_u = self.client.get("/api/admin/users", headers=headers)
        self.assertEqual(res_u.status_code, 403)

    def test_04_channel_crud_and_persistence(self):
        token = self._login("superadmin", "MiraiSuper#2026")
        headers = {"Authorization": f"Bearer {token}"}
        # Create
        r_create = self.client.post(
            "/api/admin/channels",
            headers=headers,
            json={"channel_number": 13, "name": "قناة المكتبة الذكية", "accent_color": "#22D3EE"},
        )
        self.assertEqual(r_create.status_code, 201)
        ch_id = r_create.json()["id"]
        # Update
        r_upd = self.client.put(
            f"/api/admin/channels/{ch_id}",
            headers=headers,
            json={"channel_number": 13, "name": "قناة القراءة والإبداع", "accent_color": "#38BDF8"},
        )
        self.assertEqual(r_upd.status_code, 200)
        self.assertEqual(r_upd.json()["name"], "قناة القراءة والإبداع")
        # Visible in public bootstrap immediately
        pub = self.client.get("/api/public/bootstrap").json()
        self.assertTrue(any(c["id"] == ch_id and c["name"] == "قناة القراءة والإبداع" for c in pub["channels"]))
        # Delete
        r_del = self.client.delete(f"/api/admin/channels/{ch_id}", headers=headers)
        self.assertEqual(r_del.status_code, 200)

    def test_05_draft_episodes_hidden_from_public_until_published_and_approved(self):
        token = self._login("superadmin", "MiraiSuper#2026")
        headers = {"Authorization": f"Bearer {token}"}
        pub_before = self.client.get("/api/public/bootstrap").json()
        ch_id = pub_before["channels"][0]["id"]
        prog_res = self.client.post(
            "/api/admin/programs",
            headers=headers,
            json={"channel_id": ch_id, "title": "برنامج اختبار النشر"},
        )
        self.assertEqual(prog_res.status_code, 201)
        prog_id = prog_res.json()["id"]

        # Create draft episode
        ep_payload = {
            "channel_id": ch_id,
            "program_id": prog_id,
            "episode_number": "99",
            "title": "حلقة مسودة سرية",
            "objective": "اختبار عدم ظهور المسودات للمشاهد",
            "tokkatsu_philosophy": "الإدارة الذاتية",
            "targeted_skills": ["التعاون", "القيادة"],
            "observed_skills": ["التعاون"],
            "targeted_values": ["الأمانة والانضباط"],
            "status": "draft",
            "approval_status": "pending",
            "visibility": "public",
        }
        ep_res = self.client.post("/api/admin/episodes", headers=headers, json=ep_payload)
        self.assertEqual(ep_res.status_code, 201)
        ep_id = ep_res.json()["id"]

        # Must NOT appear in public bootstrap or public search
        pub_draft = self.client.get("/api/public/bootstrap").json()
        self.assertFalse(any(e["id"] == ep_id for e in pub_draft["episodes"]))
        srch_draft = self.client.get("/api/public/search?q=مسودة").json()
        self.assertEqual(srch_draft["count"], 0)

        # Publish & approve -> MUST appear immediately
        ep_payload["status"] = "published"
        ep_payload["approval_status"] = "approved"
        ep_payload["guardian_consent_verified"] = True
        upd_res = self.client.put(f"/api/admin/episodes/{ep_id}", headers=headers, json=ep_payload)
        self.assertEqual(upd_res.status_code, 200)
        pub_after = self.client.get("/api/public/bootstrap").json()
        self.assertTrue(any(e["id"] == ep_id for e in pub_after["episodes"]))

    def test_06_ticker_live_epg_intros_and_backup(self):
        token = self._login("superadmin", "MiraiSuper#2026")
        headers = {"Authorization": f"Bearer {token}"}
        # Ticker update
        t_res = self.client.put(
            "/api/admin/ticker",
            headers=headers,
            json={"is_enabled": True, "auto_generate": True, "speed_seconds": 22, "font_size_px": 16},
        )
        self.assertEqual(t_res.status_code, 200)
        self.assertEqual(t_res.json()["speed_seconds"], 22)

        # Public bootstrap includes EPG (Africa/Cairo), Intros, Interstitials, LiveStreams
        pub = self.client.get("/api/public/bootstrap").json()
        self.assertGreaterEqual(len(pub["schedules"]), 1)
        self.assertEqual(pub["schedules"][0]["timezone"], "Africa/Cairo")
        self.assertGreaterEqual(len(pub["intros"]), 1)
        self.assertGreaterEqual(len(pub["interstitials"]), 1)
        self.assertGreaterEqual(len(pub["live_streams"]), 1)

        # Live stream status toggle
        live_id = pub["live_streams"][0]["id"]
        lv_res = self.client.patch(f"/api/admin/live/{live_id}/status?new_status=live", headers=headers)
        self.assertEqual(lv_res.status_code, 200)
        self.assertEqual(lv_res.json()["status"], "live")

        # Backup & Audit logs
        b_res = self.client.get("/api/admin/backup", headers=headers)
        self.assertEqual(b_res.status_code, 200)
        self.assertIn("Channels", b_res.json()["data"])
        a_res = self.client.get("/api/admin/audit-logs", headers=headers)
        self.assertEqual(a_res.status_code, 200)
        self.assertGreaterEqual(len(a_res.json()), 3)



    def test_07_chunked_mobile_video_upload_and_range_streaming(self):
        token = self._login("superadmin", "MiraiSuper#2026")
        headers = {"Authorization": f"Bearer {token}"}
        # Init chunked upload for a mobile .mov/.mp4 video
        r_init = self.client.post(
            "/api/admin/media/upload/init",
            headers=headers,
            json={"filename": "school_event_long.mov", "mime_type": "video/quicktime", "total_size": 2048, "visibility": "public"},
        )
        self.assertEqual(r_init.status_code, 200)
        uid = r_init.json()["upload_id"]
        # Upload two chunks
        r_c1 = self.client.post(f"/api/admin/media/upload/chunk?upload_id={uid}", headers=headers, files={"chunk": ("part1", b"A" * 1024, "application/octet-stream")})
        self.assertEqual(r_c1.status_code, 200)
        r_c2 = self.client.post(f"/api/admin/media/upload/chunk?upload_id={uid}", headers=headers, files={"chunk": ("part2", b"B" * 1024, "application/octet-stream")})
        self.assertEqual(r_c2.status_code, 200)
        self.assertEqual(r_c2.json()["received_bytes"], 2048)
        # Complete upload
        r_done = self.client.post(f"/api/admin/media/upload/complete?upload_id={uid}", headers=headers)
        self.assertEqual(r_done.status_code, 200)
        url = r_done.json()["url"]
        # Verify Range byte streaming (206 Partial Content for long video seeking)
        r_stream = self.client.get(url, headers={"Range": "bytes=0-127"})
        self.assertEqual(r_stream.status_code, 206)
        self.assertEqual(len(r_stream.content), 128)


if __name__ == "__main__":
    unittest.main(verbosity=2)
