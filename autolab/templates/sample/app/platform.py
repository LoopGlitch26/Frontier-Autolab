"""The sample product's web server: what Autolab's offline model "builds" in a dry run, so the whole loop can be tried
without a model. Real builds are the engineer's own choice of language and design; nothing here is required of them.

A public page, sign-up, the app itself, the pay link and a health check, with every visit, sign-up, use and pay click
logged. product.json says what the page shows; app/core.py is what the product does (FORM, the inputs, and
run(values), the result). Run it with `python -m app.platform`; PORT, HOST, PAY_URL and PRODUCT_DATA come from the
environment."""

import html
import json
import os
import pathlib
import secrets
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import core, events

ROOT = pathlib.Path(__file__).resolve().parent.parent
MAX_BODY = 20_000  # bytes a form may send
STYLE = """
*{box-sizing:border-box}body{margin:0;font:16px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI",system-ui,sans-serif;
color:#1d2327;background:#f7f8f8}main{max-width:720px;margin:0 auto;padding:40px 20px 64px}h1{font-size:30px;
line-height:1.2;margin:0 0 12px}h2{font-size:19px;margin:32px 0 10px}p{margin:0 0 12px}.who{color:#56616a}
ul{padding-left:20px}.box{background:#fff;border:1px solid #e1e4e6;border-radius:10px;padding:18px 20px;margin-top:18px}
label{display:block;font-size:14px;color:#56616a;margin:12px 0 4px}input,textarea{width:100%;padding:10px 12px;
font:inherit;border:1px solid #c9ced2;border-radius:8px;background:#fff}textarea{min-height:110px}
button,.pay{display:inline-block;margin-top:16px;padding:10px 18px;border:0;border-radius:8px;background:#1e7a4f;
color:#fff;font:600 15px/1.2 inherit;text-decoration:none;cursor:pointer}.price{font-size:22px;font-weight:600}
table{width:100%;border-collapse:collapse;margin-top:8px}td,th{text-align:left;padding:8px;border-bottom:1px solid #e1e4e6}
.note{font-size:13px;color:#7a858c}.err{color:#a3362b}
"""


def info():
    return json.loads((ROOT / "product.json").read_text(encoding="utf-8"))


def data_dir():
    return pathlib.Path(os.environ.get("PRODUCT_DATA") or ROOT / "data")


def page(title, body):
    return (f"<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\"><meta name=\"viewport\" "
            f"content=\"width=device-width,initial-scale=1\"><title>{html.escape(title)}</title><style>{STYLE}</style>"
            f"</head><body><main>{body}</main></body></html>")


def landing(p, error=""):
    features = "".join(f"<li>{html.escape(str(x))}</li>" for x in p.get("features") or [])
    return page(p["name"], f"""<h1>{html.escape(p['headline'])}</h1><p class="who">{html.escape(p['for_whom'])}</p>
<ul>{features}</ul><div class="box"><div class="price">${float(p['price_monthly']):,.0f} a month</div>
<form method="post" action="/signup"><label for="email">Work email</label><input id="email" name="email" type="email" required>
<label for="org">Organisation</label><input id="org" name="org" required>
{f'<p class="err">{html.escape(error)}</p>' if error else ''}<button type="submit">{html.escape(p.get('cta') or 'Start')}</button>
</form></div><p class="note">{html.escape(p['name'])}. We use your email only to run your account and to write to you about it.</p>""")


def field(f, value=""):
    name, label = html.escape(str(f["name"])), html.escape(str(f.get("label") or f["name"]))
    hint, value = html.escape(str(f.get("placeholder") or "")), html.escape(str(value))
    if f.get("type") == "textarea":
        return f'<label for="{name}">{label}</label><textarea id="{name}" name="{name}" placeholder="{hint}">{value}</textarea>'
    kind = "number" if f.get("type") == "number" else "text"
    step = ' step="any"' if kind == "number" else ""
    return (f'<label for="{name}">{label}</label><input id="{name}" name="{name}" type="{kind}"{step} placeholder="{hint}" '
            f'value="{value}">')


def result_html(out):
    parts = [f"<h2>{html.escape(str(out.get('title') or 'Result'))}</h2>"]
    if out.get("text"):
        parts.append("".join(f"<p>{html.escape(line)}</p>" for line in str(out["text"]).split("\n") if line.strip()))
    if out.get("rows"):
        head = "".join(f"<th>{html.escape(str(h))}</th>" for h in out.get("headers") or [])
        rows = "".join("<tr>" + "".join(f"<td>{html.escape(str(c))}</td>" for c in row) + "</tr>" for row in out["rows"])
        parts.append(f"<table>{f'<tr>{head}</tr>' if head else ''}{rows}</table>")
    return '<div class="box">' + "".join(parts) + "</div>"


def app_page(p, account, out=None, error="", values=None):
    form = "".join(field(f, (values or {}).get(f["name"], "")) for f in core.FORM)
    shown = result_html(out) if out else ""
    return page(p["name"], f"""<h1>{html.escape(p['name'])}</h1><p class="who">Signed in for {html.escape(account['org'])}</p>
<div class="box"><form method="post" action="/app">{form}{f'<p class="err">{html.escape(error)}</p>' if error else ''}
<button type="submit">Run</button></form></div>{shown}
<p><a class="pay" href="/pay">Start paying: ${float(p['price_monthly']):,.0f} a month</a></p>""")


class Accounts:
    """Sign-ups in data/accounts.json: each email with its organisation and a secret token kept in a cookie."""

    def __init__(self, folder):
        self.path = pathlib.Path(folder) / "accounts.json"

    def load(self):
        return json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else {}

    def add(self, email, org):
        accounts = self.load()
        account = accounts.get(email) or {"org": org, "token": secrets.token_urlsafe(24), "since": int(time.time())}
        accounts[email] = account
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(accounts, indent=1), encoding="utf-8")
        tmp.replace(self.path)
        return account

    def find(self, token):
        for email, account in self.load().items():
            if token and secrets.compare_digest(account["token"], token):
                return email, account
        return None, None


class Handler(BaseHTTPRequestHandler):
    server_version = "product"

    def log_message(self, *args):  # the event log is the record; no access log on stderr
        pass

    def send(self, code, body="", kind="text/html; charset=utf-8", headers=()):
        data = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'unsafe-inline'; form-action 'self'")
        for k, v in headers:
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def account(self):
        jar = dict(part.strip().split("=", 1) for part in (self.headers.get("Cookie") or "").split(";") if "=" in part)
        return Accounts(data_dir()).find(jar.get("t", ""))

    def form(self):
        length = int(self.headers.get("Content-Length") or 0)
        if length > MAX_BODY:
            return None
        raw = self.rfile.read(length).decode("utf-8", "replace")
        return {k: v[0].strip() for k, v in urllib.parse.parse_qs(raw).items()}

    def do_GET(self):
        route, p, log = urllib.parse.urlparse(self.path).path, info(), data_dir() / "events.jsonl"
        if route == "/health":
            return self.send(200, "ok", "text/plain")
        if route == "/":
            events.log(log, "visit")
            return self.send(200, landing(p))
        if route == "/app":
            email, account = self.account()
            if not account:
                return self.send(303, headers=[("Location", "/")])
            return self.send(200, app_page(p, account))
        if route == "/pay":
            email, account = self.account()
            events.log(log, "pay_click", email or "")
            target = os.environ.get("PAY_URL", "")
            if target.startswith("https://"):
                return self.send(302, headers=[("Location", target)])
            return self.send(200, page(p["name"], "<h1>Thank you</h1><p>Payments open soon. We will email you the "
                                                  "moment they do.</p>"))
        return self.send(404, page("Not found", "<h1>Not found</h1>"))

    def do_POST(self):
        route, p, log = urllib.parse.urlparse(self.path).path, info(), data_dir() / "events.jsonl"
        values = self.form()
        if values is None:
            return self.send(413, page("Too large", "<h1>That was too much to send.</h1>"))
        if route == "/signup":
            email, org = values.get("email", ""), values.get("org", "")
            if "@" not in email or len(email) > 200 or not org or len(org) > 200:
                return self.send(400, landing(p, "Enter a work email and your organisation."))
            account = Accounts(data_dir()).add(email.lower(), org)
            events.log(log, "signup", email)
            cookie = f"t={account['token']}; HttpOnly; SameSite=Lax; Path=/; Max-Age=31536000"
            return self.send(303, headers=[("Location", "/app"), ("Set-Cookie", cookie)])
        if route == "/app":
            email, account = self.account()
            if not account:
                return self.send(303, headers=[("Location", "/")])
            try:
                out = core.run({f["name"]: values.get(f["name"], "") for f in core.FORM})
            except (ValueError, KeyError, TypeError) as e:  # the product's own refusals, shown to the person
                return self.send(400, app_page(p, account, error=str(e)[:300], values=values))
            events.log(log, "use", email)
            return self.send(200, app_page(p, account, out if isinstance(out, dict) else {"text": str(out)}, values=values))
        return self.send(404, page("Not found", "<h1>Not found</h1>"))


def serve(port=None, host=None):
    server = ThreadingHTTPServer((host or os.environ.get("HOST", "127.0.0.1"), int(port or os.environ.get("PORT", 8080))),
                                 Handler)
    return server


if __name__ == "__main__":
    s = serve()
    print(f"serving on http://{s.server_address[0]}:{s.server_address[1]}", flush=True)
    s.serve_forever()
