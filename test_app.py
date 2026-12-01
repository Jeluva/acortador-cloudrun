import os, tempfile, unittest
os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(), "t.db")
import app


class T(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        app.init_db()

    def test_flujo(self):
        s, r = app.create_link("https://example.com", "ejem")
        self.assertEqual((s, r["code"]), (201, "ejem"))
        self.assertEqual(app.create_link("https://example.com", "ejem")[0], 409)
        self.assertEqual(app.register_click("ejem"), "https://example.com")
        self.assertEqual(app.get_link("ejem")["clicks"], 1)
        self.assertTrue(app.delete_link("ejem"))
        self.assertIsNone(app.register_click("ejem"))

    def test_validacion(self):
        self.assertEqual(app.create_link("javascript:alert(1)")[0], 400)
        self.assertEqual(app.create_link("https://a.com", "api")[0], 400)
        s, r = app.create_link("https://a.com")
        self.assertEqual(len(r["code"]), 6)


if __name__ == "__main__":
    unittest.main()
