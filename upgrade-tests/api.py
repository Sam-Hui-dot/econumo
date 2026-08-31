import json
import urllib.error
import urllib.request


BASE_URL = "http://127.0.0.1:18184"


def request(method, path, body=None, token=None):
    data = None if body is None else json.dumps(body).encode()
    headers = {"Accept": "application/json"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(BASE_URL + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=15) as response:
            result = json.load(response)
    except urllib.error.HTTPError as error:
        detail = error.read().decode(errors="replace")
        raise AssertionError(f"{method} {path} returned HTTP {error.code}: {detail}") from error

    if isinstance(result, dict) and "success" in result:
        if not result["success"]:
            raise AssertionError(f"{method} {path} failed: {result}")
        return result.get("data", {})
    return result


def post(path, body, token=None):
    return request("POST", path, body, token)


def get(path, token):
    return request("GET", path, token=token)


def login(email, password):
    return post("/api/v1/user/login-user", {"username": email, "password": password})


def item_by(items, key, value):
    matches = [item for item in items if item.get(key) == value]
    assert len(matches) == 1, f"expected one {key}={value!r}, got {matches!r}"
    return matches[0]
