"""Blueprint integration tests, isolated SQLite and real JWT (no GEE calls)."""
import unittest
from flask import Flask
from flask_jwt_extended import create_access_token
from backend.extensions import db, jwt, limiter
from backend.models.user import User
from backend.models.webgis_layer import WebGISLayer
from backend.routes.comparison_routes import comparison_bp


class ForecastAPITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        app = Flask(__name__)
        app.config.update(TESTING=True, SQLALCHEMY_DATABASE_URI="sqlite://",
                          JWT_SECRET_KEY="test-only-not-production-32-bytes",
                          RATELIMIT_ENABLED=False)
        db.init_app(app)
        jwt.init_app(app)
        limiter.init_app(app)
        app.register_blueprint(comparison_bp)
        with app.app_context():
            User.__table__.create(db.engine)
            WebGISLayer.__table__.create(db.engine)
            db.session.add(User(id=1, username="forecasttest", email="forecast@example.invalid",
                                role="USER", is_active=True, email_verified=True))
            db.session.add(WebGISLayer(code="tvdi", name="TVDI", is_enabled=False))
            db.session.commit()
            cls.headers = {"Authorization": "Bearer " + create_access_token(identity="1")}
        cls.app = app
        cls.client = app.test_client()

    def test_ai_requires_login(self):
        self.assertEqual(self.client.post("/api/comparison/forecast/assessment").status_code,401)

    def test_ai_version_and_model(self):
        from unittest.mock import patch, MagicMock
        query = "?indicator=rainfall&months=12&start=origin"
        endpoint = "/api/comparison/forecast/assessment"+query
        d = self.client.get("/api/comparison/forecast"+query,headers=self.headers).get_json()
        self.assertEqual(self.client.post(endpoint,json={"version":"bad"},headers=self.headers).status_code,409)
        body={"version": d["version"]}
        self.assertEqual(self.client.post(endpoint,json=body,headers=self.headers).status_code,503)
        response = MagicMock()
        response.status_code=200
        response.iter_content.return_value=[br'{"candidates":[{"finishReason":"STOP","content":{"parts":[{"text":"{\"trend\":\"OK\"}"}]}}]}']
        with patch.dict(self.app.config, GEMINI_API_KEY="test",GEMINI_MODEL="gemini-test"), patch("requests.post") as post:
            post.return_value.__enter__.return_value=response
            result=self.client.post(endpoint,json=body,headers=self.headers)
            self.assertEqual(result.get_json()["text"],"OK")
            self.assertNotIn("forecast@example.invalid",str(post.call_args.kwargs["json"]))

    def test_auth_required(self):
        self.assertEqual(self.client.get("/api/comparison/forecast").status_code, 401)

    def test_options(self):
        self.assertEqual(self.client.options("/api/comparison/forecast").status_code, 200)

    def test_invalid_parameter(self):
        for query in ("indicator=bad", "months=100", "start=bad"):
            self.assertEqual(self.client.get("/api/comparison/forecast?" + query, headers=self.headers).status_code, 400)

    def test_disabled_layer(self):
        self.assertEqual(self.client.get("/api/comparison/forecast?indicator=tvdi",
                                         headers=self.headers).status_code, 403)

    def test_forecast_fallback(self):
        response = self.client.get("/api/comparison/forecast?indicator=temperature&months=6&start=origin",
                                   headers=self.headers)
        self.assertEqual(response.status_code, 200)
        d = response.get_json()
        self.assertEqual(d["origin"], "2025-12")
        self.assertEqual(d["historical_valid"], 192)
        self.assertEqual(len(d["forecast"]), 6)
        self.assertTrue(any("đồng bộ" in w for w in d["warnings"]))


if __name__ == "__main__":
    unittest.main(verbosity=2)
