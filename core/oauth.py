"""
Google OAuth 2.0 for installed apps: PKCE (S256) + a temporary loopback listener.

THREADING: OAuthFlow.run() BLOCKS (it waits for the browser callback). It must be called
on a WORKER thread, never the GUI thread. The GUI builds the flow, runs it in a QThread,
and gets the result back via a signal. cancel() unblocks the wait within ~1s.

SECURITY:
  * Public client: end users never type a client_id/secret. Distribution mode uses the
    bundled BedVibe Client ID; client_secret resolves to "" and is never sent.
  * PKCE S256 + CSRF `state` are always used.
  * A local diagnostic log records the exact authorization request with `state` redacted;
    the PKCE verifier and all tokens are NEVER logged.
"""
import base64
import hashlib
import http.server
import secrets
import threading
import time
import urllib.parse
import webbrowser

from . import app_identity, config, secure_store
from .config import AUTH_ENDPOINT, REVOKE_ENDPOINT, SCOPE_READ, TOKEN_ENDPOINT, load_app_config

_access_cache = {"token": None, "exp": 0.0}

_OAUTH_ERRORS = {
    "access_denied": "You declined consent, or your Google account isn't on the app's test-user list.",
    "admin_policy_enforced": "A Google Workspace admin policy blocked this app.",
    "invalid_scope": "Google rejected the requested scope.",
    "invalid_request": "Google rejected the request as invalid (see the diagnostic log).",
    "org_internal": "This OAuth client is set to Internal; it must be External.",
}


# ---------------------------------------------------------------- diagnostics
def _diag(msg: str):
    try:
        with open(config.data_dir() / "oauth_diag.log", "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')}  {msg}\n")
    except Exception:
        pass


def _redact_url(url: str) -> str:
    parts = urllib.parse.urlparse(url)
    q = urllib.parse.parse_qs(parts.query)
    if "state" in q:
        q["state"] = ["<redacted>"]
    # code_challenge is a public SHA-256 hash, safe to keep; the PKCE verifier is never in the URL.
    flat = urllib.parse.urlencode({k: v[0] for k, v in q.items()})
    return urllib.parse.urlunparse(parts._replace(query=flat))


def _human_oauth_error(code: str) -> str:
    return _OAUTH_ERRORS.get(code, f"Google returned error: {code}")


def _token_error(r) -> str:
    try:
        j = r.json()
        return j.get("error_description") or j.get("error") or f"HTTP {r.status_code}"
    except Exception:
        return f"HTTP {r.status_code}"


def _build_token_body(client_id, code, code_verifier, redirect_uri, client_secret="") -> dict:
    """Authorization-code exchange body. PKCE code_verifier + client_id + code + redirect_uri +
    grant_type are always present. client_secret is included ONLY when non-empty — a desktop/
    installed PUBLIC client omits it entirely (no validation requires it). No tokens are logged."""
    body = {
        "client_id": client_id,
        "code": code,
        "code_verifier": code_verifier,
        "grant_type": "authorization_code",
        "redirect_uri": redirect_uri,
    }
    if client_secret:
        body["client_secret"] = client_secret
    return body


# ---------------------------------------------------------------- PKCE / handler
def _pkce_pair():
    verifier = base64.urlsafe_b64encode(secrets.token_bytes(64)).rstrip(b"=").decode("ascii")
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode("ascii")).digest()).rstrip(b"=").decode("ascii")
    return verifier, challenge


def _make_handler():
    class _H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            self.server.result_code = (q.get("code") or [None])[0]
            self.server.result_error = (q.get("error") or [None])[0]
            self.server.result_state = (q.get("state") or [None])[0]
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(b"<!doctype html><h2>BedVibe Mail Bridge</h2>"
                             b"<p>You can close this tab and return to the app.</p>")

        def log_message(self, *a):
            pass

    return _H


# ---------------------------------------------------------------- the flow
class OAuthFlow:
    """One consent attempt. build() on the GUI thread (fast); run() on a worker thread."""

    def __init__(self, scopes):
        self.scopes = list(scopes)
        self._cancel = threading.Event()
        self._verifier, self._challenge = _pkce_pair()
        self._state = secrets.token_urlsafe(24)
        self._srv = None
        self.port = None
        self.redirect_uri = None
        self.auth_url = None
        self._params = None
        self._built = False

    def build(self) -> str:
        cfg = load_app_config()
        self._client_id = cfg["client_id"]
        self._client_secret = cfg.get("client_secret", "")
        self._srv = http.server.HTTPServer(("127.0.0.1", 0), _make_handler())
        self._srv.timeout = 1
        self._srv.result_code = self._srv.result_error = self._srv.result_state = None
        self.port = self._srv.server_address[1]
        self.redirect_uri = f"http://127.0.0.1:{self.port}/"
        self._params = {
            "client_id": self._client_id,
            "response_type": "code",
            "redirect_uri": self.redirect_uri,
            "scope": " ".join(self.scopes),
            "code_challenge": self._challenge,
            "code_challenge_method": "S256",
            "access_type": "offline",
            "prompt": "consent",
            "state": self._state,
        }
        self.auth_url = AUTH_ENDPOINT + "?" + urllib.parse.urlencode(self._params)
        self._built = True
        _diag("AUTHORIZE " + _redact_url(self.auth_url))
        for label, ok in self.verification():
            _diag(f"  verify [{'OK' if ok else 'FAIL'}] {label}")
        return self.auth_url

    def verification(self):
        """Checks on the authorization request (no network). Returns [(label, bool)]."""
        p = self._params or {}
        return [
            ("client_id == bundled BedVibe Desktop ID",
             p.get("client_id") == app_identity.BEDVIBE_GOOGLE_CLIENT_ID),
            ("scope == gmail.readonly only", self.scopes == [SCOPE_READ]),
            ("code_challenge_method == S256", p.get("code_challenge_method") == "S256"),
            ("redirect_uri == temporary 127.0.0.1 loopback",
             str(p.get("redirect_uri", "")).startswith("http://127.0.0.1:")),
            ("no Drive / Send / Trash scope requested",
             not any(("drive" in s or "gmail.send" in s or "gmail.modify" in s) for s in self.scopes)),
        ]

    def run(self, timeout: int = 300) -> dict:
        """BLOCKS on a worker thread. Returns {status: success|cancel|timeout|error, ...}."""
        if not self._built:
            self.build()
        try:
            webbrowser.open(self.auth_url)
        except Exception as e:
            self.close()
            return {"status": "error", "error": f"Could not open the browser: {e}"}
        deadline = time.time() + timeout
        try:
            while not self._cancel.is_set():
                if time.time() > deadline:
                    return {"status": "timeout"}
                self._srv.handle_request()  # returns after <=1s if no callback yet
                if self._srv.result_code or self._srv.result_error:
                    break
            if self._cancel.is_set():
                return {"status": "cancel"}
            err, code, ret_state = self._srv.result_error, self._srv.result_code, self._srv.result_state
        finally:
            self.close()
        if err:
            _diag(f"callback error: {err}")
            return {"status": "error", "error": _human_oauth_error(err)}
        if ret_state != self._state:
            return {"status": "error", "error": "State mismatch (possible CSRF) — sign-in aborted."}
        if not code:
            return {"status": "error", "error": "No authorization code received."}
        return self._exchange(code)

    def _exchange(self, code: str) -> dict:
        import requests
        # The authorization `code`, PKCE `code_verifier`, and all tokens are NEVER logged.
        # We use plain requests.post(data=dict) — no OAuth library, no auth=, so no Basic header.
        data = _build_token_body(self._client_id, code, self._verifier,
                                 self.redirect_uri, self._client_secret)
        try:
            r = requests.post(TOKEN_ENDPOINT, data=data, timeout=30)
        except Exception as e:
            return {"status": "error", "error": f"Token request failed: {e}"}
        try:
            j = r.json()
        except Exception:
            j = {}
        err, desc = j.get("error", ""), j.get("error_description", "")
        # SAFE diagnostics only: status, Google error/desc, field NAMES, header sanity.
        _diag("TOKEN POST endpoint=%s status=%s error=%r error_description=%r sent_field_names=%s "
              "content_type=%r authorization_header_present=%s" % (
                  TOKEN_ENDPOINT, r.status_code, err, desc, sorted(data.keys()),
                  r.request.headers.get("Content-Type"), "Authorization" in r.request.headers))
        if not r.ok:
            return {"status": "error",
                    "error": f"Token exchange failed (HTTP {r.status_code}): {desc or err or 'unknown error'}"}
        if "refresh_token" not in j:
            return {"status": "error", "error": "No refresh_token returned (needs offline access + fresh consent)."}
        _access_cache["token"] = j.get("access_token")
        _access_cache["exp"] = time.time() + int(j.get("expires_in", 3600)) - 60
        secure_store.save_tokens({"refresh_token": j["refresh_token"], "scopes": self.scopes, "account_email": None})
        email = None
        try:
            from . import gmail
            email = gmail.get_profile().get("emailAddress")
            saved = secure_store.load_tokens()
            saved["account_email"] = email
            secure_store.save_tokens(saved)
        except Exception:
            pass
        _diag("TOKEN POST ok=200 (refresh token stored; no token/code/verifier value logged)")
        return {"status": "success", "email": email}

    def cancel(self):
        self._cancel.set()

    def close(self):
        try:
            if self._srv:
                self._srv.server_close()
                self._srv = None
        except Exception:
            pass


def run_consent(scopes) -> dict:
    """Synchronous convenience (NOT for the GUI thread). Raises on non-success."""
    flow = OAuthFlow(scopes)
    res = flow.run()
    if res.get("status") == "success":
        return res
    raise RuntimeError(res.get("error") or res.get("status"))


# ---------------------------------------------------------------- tokens / status
def get_access_token() -> str:
    if _access_cache["token"] and time.time() < _access_cache["exp"]:
        return _access_cache["token"]
    saved = secure_store.load_tokens()
    if not saved or not saved.get("refresh_token"):
        raise RuntimeError("Not connected. Open BedVibe Mail Bridge and click 'Connect Gmail' first.")
    cfg = load_app_config()
    data = {"client_id": cfg["client_id"], "grant_type": "refresh_token", "refresh_token": saved["refresh_token"]}
    if cfg.get("client_secret"):
        data["client_secret"] = cfg["client_secret"]
    import requests
    r = requests.post(TOKEN_ENDPOINT, data=data, timeout=30)
    if not r.ok:
        raise RuntimeError("Token refresh failed. Reconnect Gmail in the app.")
    j = r.json()
    _access_cache["token"] = j["access_token"]
    _access_cache["exp"] = time.time() + int(j.get("expires_in", 3600)) - 60
    return _access_cache["token"]


def granted_scopes() -> list:
    saved = secure_store.load_tokens()
    return (saved or {}).get("scopes", [])


def is_connected() -> bool:
    saved = secure_store.load_tokens()
    return bool(saved and saved.get("refresh_token"))


def revoke_and_disconnect() -> None:
    saved = secure_store.load_tokens()
    if saved and saved.get("refresh_token"):
        try:
            import requests
            requests.post(REVOKE_ENDPOINT, data={"token": saved["refresh_token"]}, timeout=15)
        except Exception:
            pass
    secure_store.clear_tokens()
    _access_cache["token"] = None
    _access_cache["exp"] = 0.0
