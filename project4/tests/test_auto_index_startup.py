"""Check that startup refreshes only enabled lessons in published courses."""
import importlib.util
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts/project 4"


@pytest.fixture
def helper(monkeypatch):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    spec = importlib.util.spec_from_file_location("index_published_lessons", SCRIPTS / "index_published_lessons.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def client_for(failure=False):
    calls = []
    def handler(request):
        path = request.url.path
        calls.append(path)
        if path == "/api/auth/login":
            return httpx.Response(200, headers={"set-cookie": "access_token=admin; Path=/"})
        if path == "/api/auth/me":
            return httpx.Response(200,json={"role":"ADMIN","email":"admin@example.com"})
        if path == "/api/auth/logout":
            return httpx.Response(200)
        if path == "/api/classes/management":
            return httpx.Response(200,json=[{"id":1,"title":"Java","courseStatus":"PUBLISHED"},
                                            {"id":2,"title":"Draft","courseStatus":"DRAFT"}])
        if path == "/api/v1/knowledge/courses/1/lessons":
            return httpx.Response(200,json=[{"id":"a","title":"First","enabled":True},
                                           {"id":"b","title":"Disabled","enabled":False},
                                           {"id":"c","title":"Unchanged","enabled":True},
                                           {"id":"d","title":"Removed","enabled":True}])
        if path.endswith("/a/sync"):
            if calls.count(path)==1:
                return httpx.Response(401)
            return httpx.Response(503 if failure else 200,json={"duplicate":False})
        if path.endswith("/c/sync"):
            return httpx.Response(200,json={"duplicate":True})
        if path.endswith("/d/sync"):
            return httpx.Response(200,text="null",headers={"content-type":"application/json"})
        raise AssertionError(path)
    return httpx.Client(base_url="http://test",transport=httpx.MockTransport(handler)), calls


@pytest.mark.parametrize("failure", [False,True])
def test_startup_auto_index(helper, monkeypatch, failure, capsys):
    client, calls = client_for(failure)
    monkeypatch.setattr(helper, "httpx", SimpleNamespace(Client=lambda **_:client, HTTPError=httpx.HTTPError))
    assert helper.main() == int(failure)
    assert calls.count("/api/auth/login")==2
    assert not any("/b/sync" in path or "/courses/2/" in path for path in calls)
    assert calls[-1]=="/api/auth/logout"
    output=capsys.readouterr()
    if failure:
        assert "FAIL" in output.err
    else:
        assert "Indexed: First" in output.out and "PASS: Existing published lessons" in output.out
        assert "Indexed: Unchanged" not in output.out


def test_startup_login_failure_and_entrypoint(helper, monkeypatch):
    import runpy
    client = httpx.Client(base_url="http://test",transport=httpx.MockTransport(lambda _:httpx.Response(401)))
    monkeypatch.setattr(httpx,"Client",lambda **_:client)
    with pytest.raises(SystemExit) as result:
        runpy.run_path(str(SCRIPTS / "index_published_lessons.py"),run_name="__main__")
    assert result.value.code==1
