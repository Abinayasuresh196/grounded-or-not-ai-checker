"""Integration tests for the local HTTP API and bundled React assets."""

import json
import threading
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest

from app import MAX_TEXT_LENGTH, create_server
from checker import check_answer
from examples import EXAMPLES


@pytest.fixture(scope="module")
def server_url():
    server = create_server(0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()
    server.server_close()
    thread.join()


def get_json(url):
    with urlopen(url, timeout=5) as response:
        return json.load(response)


def post(url, value, content_type="application/json"):
    body = json.dumps(value).encode("utf-8")
    request = Request(url, data=body, headers={"Content-Type": content_type})
    with urlopen(request, timeout=5) as response:
        return json.load(response)


def test_health(server_url):
    assert get_json(server_url + "/api/health")["status"] == "ready"


def test_examples_endpoint(server_url):
    assert get_json(server_url + "/api/examples")["examples"] == EXAMPLES


@pytest.mark.parametrize("case", EXAMPLES, ids=[case["name"] for case in EXAMPLES])
def test_check_endpoint_matches_original_checker(server_url, case):
    report = post(server_url + "/api/check", {"reference": case["reference"], "answer": case["answer"]})
    assert report == check_answer(case["reference"], case["answer"])
    assert report["overall_verdict"] == case["expected_verdict"]


def test_empty_inputs(server_url):
    assert post(server_url + "/api/check", {"reference": "", "answer": ""})["summary"]["total_claims"] == 0


@pytest.mark.parametrize("body,status", [
    ({"reference": 123, "answer": "text"}, 400),
    ({"reference": "text"}, 400),
    ({"reference": "x" * (MAX_TEXT_LENGTH + 1), "answer": ""}, 413),
])
def test_bad_requests(server_url, body, status):
    with pytest.raises(HTTPError) as error:
        post(server_url + "/api/check", body)
    assert error.value.code == status


def test_wrong_content_type(server_url):
    with pytest.raises(HTTPError) as error:
        post(server_url + "/api/check", {}, "text/plain")
    assert error.value.code == 415


def test_unknown_api(server_url):
    with pytest.raises(HTTPError) as error:
        get_json(server_url + "/api/not-real")
    assert error.value.code == 404


def test_frontend_and_assets(server_url):
    import re
    with urlopen(server_url, timeout=5) as response:
        assert response.status == 200
        html = response.read().decode("utf-8")
    assert "Grounded or Not" in html
    for asset in re.findall(r'(?:src|href)="(/assets/[^"]+)"', html):
        with urlopen(server_url + asset, timeout=5) as response:
            assert response.status == 200
            assert response.read()
