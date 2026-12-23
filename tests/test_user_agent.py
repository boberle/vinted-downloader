from __future__ import annotations

from typing import Any

import pytest
import requests

from vinted_downloader import (
    DEFAULT_USER_AGENT,
    FIREFOX_VERSIONS_URL,
    VintedClient,
    get_user_agent,
)

FIREFOX_162 = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:162.0) "
    "Gecko/20100101 Firefox/162.0"
)


def make_response(body: bytes, status_code: int = 200) -> requests.Response:
    response = requests.Response()
    response.status_code = status_code
    response._content = body
    return response


def test_get_user_agent_uses_latest_firefox(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[str, Any]] = []

    def fake_get(url: str, timeout: Any = None) -> requests.Response:
        calls.append((url, timeout))
        return make_response(
            b'{"FIREFOX_ESR": "153.9.0esr", "FIREFOX_NIGHTLY": "164.0a1",'
            b' "LATEST_FIREFOX_VERSION": "162.0.2"}'
        )

    monkeypatch.setattr(requests, "get", fake_get)

    assert get_user_agent() == FIREFOX_162
    [(url, timeout)] = calls
    assert url == FIREFOX_VERSIONS_URL
    assert timeout is not None


@pytest.mark.parametrize(
    "result",
    [
        requests.ConnectionError("no network"),
        requests.Timeout("too slow"),
        make_response(b"oops", status_code=500),
        make_response(b"<html>not json</html>"),
        make_response(b"{}"),
        make_response(b"[]"),
        make_response(b'{"LATEST_FIREFOX_VERSION": null}'),
        make_response(b'{"LATEST_FIREFOX_VERSION": ""}'),
    ],
    ids=[
        "connection-error",
        "timeout",
        "http-error",
        "not-json",
        "missing-key",
        "unexpected-type",
        "null-version",
        "empty-version",
    ],
)
def test_get_user_agent_falls_back_to_default(
    monkeypatch: pytest.MonkeyPatch,
    result: requests.Response | Exception,
) -> None:
    def fake_get(url: str, timeout: Any = None) -> requests.Response:
        if isinstance(result, Exception):
            raise result
        return result

    monkeypatch.setattr(requests, "get", fake_get)

    assert get_user_agent() == DEFAULT_USER_AGENT


def test_client_sends_the_user_agent(monkeypatch: pytest.MonkeyPatch) -> None:
    sent: list[requests.PreparedRequest] = []

    def fake_send(
        self: requests.Session, request: requests.PreparedRequest, **_: Any
    ) -> requests.Response:
        sent.append(request)
        if request.url == FIREFOX_VERSIONS_URL:
            return make_response(b'{"LATEST_FIREFOX_VERSION": "162.0.2"}')
        return make_response(b"")

    monkeypatch.setattr(requests.Session, "send", fake_send)

    VintedClient(vinted_tld="fr")

    assert [request.url for request in sent] == [
        FIREFOX_VERSIONS_URL,
        "https://www.vinted.fr/",
    ]
    assert sent[1].headers["User-Agent"] == FIREFOX_162
