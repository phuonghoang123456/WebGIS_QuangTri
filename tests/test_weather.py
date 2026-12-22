import unittest
from datetime import datetime,timedelta
from unittest.mock import patch
from backend.services.weather_outlook import normalize, outlook, VN, FIELDS
from backend.services.forecast_review import fingerprint
from tests import test_forecast_api as api

def fixture():
    now=datetime.now(VN)
    days={"time":[(now.date()+timedelta(days=i)).isoformat() for i in range(7)]}
    for f,v in zip(FIELDS,(23,35,50,70,50,95)):
        days[f]=[v]*7
    return {"daily":days,"daily_units":{k:v[1] for k,v in FIELDS.items()},"utc_offset_seconds":25200}

class WeatherTests(unittest.TestCase):
    def test_flags(self):
        d=normalize(fixture(),"dongha",datetime.now(VN))
        self.assertEqual(len(d["days"][0]["flags"]),4)

    def test_null(self):
        b=fixture()
        b["daily"]["precipitation_sum"][0]=None
        day=normalize(b,"khesanh",datetime.now(VN))["days"][0]
        self.assertTrue(day["missing"])
        self.assertIsNone(day["rain"])
        self.assertEqual(len(day["flags"]),3)

    def test_invalid_date(self):
        b=fixture()
        b["daily"]["time"][0]="2020-01-01"
        with self.assertRaises(ValueError):
            normalize(b,"dongha",datetime.now(VN))

    def test_unavailable(self):
        with patch("requests.get") as get:
            get.return_value.status_code=503
            with self.assertRaises(ValueError):
                outlook("cuaviet")

    def test_endpoint(self):
        a=api.ForecastAPITests
        a.setUpClass()
        url="/api/comparison/forecast/weather"
        self.assertEqual(a.client.get(url).status_code,401)
        self.assertEqual(a.client.get(url+"?site=bad",headers=a.headers).status_code,400)
        with patch("requests.get") as get:
            get.return_value.status_code=200
            get.return_value.json.return_value=fixture()
            res=a.client.get(url,headers=a.headers).get_json()
            self.assertEqual(res["version"],fingerprint(res["days"]))
            q="?indicator=temperature&months=6&start=origin"
            f=a.client.get("/api/comparison/forecast"+q,headers=a.headers).get_json()
            body=dict(version=f["version"],site="dongha",weather_version=res["version"])
            with patch("backend.routes.comparison_routes.narrative",return_value={"text":"OK"}) as ai:
                resp=a.client.post("/api/comparison/forecast/assessment"+q,json=body,headers=a.headers)
                self.assertEqual(resp.status_code,200)
                self.assertEqual(ai.call_args.args[0]["weather"]["days"],res["days"])
                body["weather_version"]="old"
                self.assertEqual(a.client.post("/api/comparison/forecast/assessment"+q,json=body,headers=a.headers).status_code,409)
