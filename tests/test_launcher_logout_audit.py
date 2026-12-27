"""桌面壳关窗退出审计：读 sessionStorage token + POST /api/auth/logout。"""
import http.server
import threading

import launcher


class _FakeWin:
    def __init__(self, value=None, exc=None, delay=0.0):
        self.value = value
        self.exc = exc
        self.delay = delay
        self.scripts = []

    def evaluate_js(self, script):
        self.scripts.append(script)
        if self.delay:
            threading.Event().wait(self.delay)
        if self.exc:
            raise self.exc
        return self.value


def test_desktop_token_reads_session_storage():
    win = _FakeWin(value="abc.def.token")
    assert launcher._desktop_token(win) == "abc.def.token"
    assert "tostiyk_token" in win.scripts[0]
    assert "sessionStorage" in win.scripts[0]


def test_desktop_token_handles_null_and_errors():
    assert launcher._desktop_token(_FakeWin(value="null")) == ""
    assert launcher._desktop_token(_FakeWin(value=None)) == ""
    assert launcher._desktop_token(_FakeWin(exc=RuntimeError("boom"))) == ""


def test_desktop_token_does_not_block_close():
    win = _FakeWin(value="late", delay=1.0)
    assert launcher._desktop_token(win, timeout=0.05) == ""


def test_post_desktop_logout_calls_endpoint_with_bearer():
    seen = {}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_POST(self):  # noqa: N802
            seen["path"] = self.path
            seen["auth"] = self.headers.get("Authorization")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"ok": true}')

        def log_message(self, *args):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        launcher._post_desktop_logout("127.0.0.1", port, "tok-123", _Logger())
        assert seen == {"path": "/api/auth/logout", "auth": "Bearer tok-123"}
    finally:
        server.shutdown()
        server.server_close()


def test_post_desktop_logout_skips_without_token():
    # 没有 token 时不应发任何请求（端口不可用也不会报错）
    launcher._post_desktop_logout("127.0.0.1", 1, "", _Logger())


class _Logger:
    def info(self, *args, **kwargs):
        pass

    def warning(self, *args, **kwargs):
        pass