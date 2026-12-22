import json
import unittest
from unittest.mock import MagicMock,patch
from backend.services.forecast_service import forecast
from backend.services.forecast_review import narrative


class BulletinTests(unittest.TestCase):
    def call(self, parts):
        d=forecast("rainfall",12,start="origin")
        d["weather"]={"name":"Đông Hà","days":[]}
        response=MagicMock(status_code=200)
        payload={"candidates":[{"finishReason":"STOP","content":{"parts":[{"text":json.dumps(parts)}]}}]}
        response.iter_content.return_value=[json.dumps(payload).encode()]
        with patch("requests.post") as post:
            post.return_value.__enter__.return_value=response
            return narrative(d,{"GEMINI_API_KEY":"test","GEMINI_MODEL":"gemini-test"})

    def test_separate_sections(self):
        items={"weather":"Mưa tập trung giữa kỳ.","trend":"Lượng mưa gần mức trung bình."}
        self.assertEqual(self.call(items)["sections"],items)

    def test_invented_numbers(self):
        with self.assertRaises(ValueError):
            self.call({"weather":"Mưa 300 mm.","trend":"Có chênh lệch."})

    def test_missing_section(self):
        with self.assertRaises(ValueError):
            self.call({"trend":"Có chênh lệch."})

    def test_reject_unknown(self):
        with self.assertRaises(ValueError):
            self.call({"weather":"Có mưa.","trend":"Ít biến động.","extra":"Test"})
