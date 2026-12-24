from fastapi.testclient import TestClient

from serve import app, gate

client = TestClient(app)
job = {"task": "验证用券下单", "fault": "price", "variant": 2}
headers = {"X-Local-Demo": "testpilot"}


def test_scope():
    assert client.post("/run", json=job).status_code == 403
    for extra in [
        dict(url="https://example.org"),
        dict(task="查明天天气"),
        dict(fault="short"),
        dict(variant=7),
    ]:
        assert client.post("/run", json=job | extra, headers=headers).status_code == 422
    assert client.get("/sample/frames/report.json").status_code == 404
    assert client.get("/sample/frames/coupon-2-price-1.jpg").status_code == 200
    assert client.get("/", headers={"host": "other.invalid"}).status_code == 400


def test_concurrency_limit():
    with gate:
        assert client.post("/run", json=job, headers=headers).status_code == 409


def test_replay():
    result = client.post("/run", json=job, headers=headers).json()
    case = result["case"]
    assert case["status"] == "fail" and case["planner"] == "rules"
    assert result["images"][case["steps"][-1]["shot"]].startswith(
        "data:image/jpeg;base64,"
    )
