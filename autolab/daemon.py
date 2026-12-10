"""The Autolab daemon: one local server that owns every lab; each client is a thin view of it.

    GET  /api/providers                      each model provider: ready or not, its models; never a key
    POST /api/providers/<id>                 save a key, address or prices {key, base_url, price_in, price_out, forget}
    POST /api/providers/<id>/test            ask the provider for its models, to check the connection
    GET  /api/roles, POST /api/roles         the roster new labs start with {roles}; POST /api/roles/reset restores it
    GET  /api/skills                         the skills (SKILL.md files) roles can carry
    GET  /api/compute, POST /api/compute     where MVP tests can run: your own machine {ssh} or your own {command}
    GET  /api/labs                           every lab, with its status bucket
    POST /api/labs                           start a lab {goal, world, model, target, independence, spend_cap, cycles, key}
    GET  /api/labs/<id>                      a lab: contract, stages, cycles, agents, bets, claims, sources, approvals
    GET  /api/labs/<id>/timeline?after=&agent=&last=   append-only timeline, paged by sequence
    GET  /api/labs/<id>/sources/<sid>        a saved source, as read by the agent
    GET  /api/labs/<id>/files[/<path>]       the lab's workspace: reports, research, specs and the MVP's code
    GET  /api/labs/<id>/terminal             the terminal's commands and what they printed, from the record
    GET  /api/labs/<id>/proof/<name>.tkb     a Tracekit bundle from the lab's proof folder
    GET  /api/labs/<id>/why                  what "what moved the pick" would cost: {calls, dollars}
    POST /api/labs/<id>/why                  ask the board's decision again with one input taken away each time
                                             {cycle, trials, budget}; the report comes to the CEO's chat and reports/
    POST /api/labs/<id>/terminal             run one command {cmd}: a lab command (/help) or a shell command in the
                                             lab's folder; kept in the record
    GET  /api/labs/<id>/download/<path>      one workspace file, as a download
    GET  /api/labs/<id>/export               the whole lab as a zip: its folder and record.json with every row
    POST /api/labs/<id>/chat                 ask any agent anything {agent, text}; it replies on its timeline from the
                                             lab's record; to the CEO during a run it also steers the run
    POST /api/labs/<id>/messages             a note from the founder {text, message_id}
    POST /api/labs/<id>/stop                 stop at the next step
    POST /api/labs/<id>/review               the founder's judgement of the pick {believe, fair: yes|unsure|no, missed, note}
    POST /api/labs/<id>/tests                a real test of the pick and its result {test, result: passed|failed|unclear,
                                             numbers, note}; entries are only ever added
    POST /api/labs/<id>/operate              run the pick through 24 simulated months {budget}; see autolab/sim.py
    POST /api/labs/<id>/deepen               keep refining a finished lab's best bet at its weak points {rounds, budget};
                                             tries a new direction after each miss and keeps the best
    POST /api/labs/<id>/rejudge              measure the score's wobble: judge a scored bet again {task, times}; logs
                                             every run's score, changes nothing
    POST /api/approvals/<id>                 answer an approval {answer}
    GET  /api/events                         server-sent events for every change
    GET  /api/workspaces...                  the recorded benchmark runs (read-only)

It listens on 127.0.0.1 only, refuses a non-local Host (DNS rebinding) and a cross-site Origin, and accepts
only JSON bodies on POST, so a web page elsewhere can neither read the lab nor act on it.
"""

import errno
import http.client
import json
import os
import pathlib
import re
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlparse

from . import compute, org
from .db import DB, Bus
from .engine import Engine
from .keys import CATALOG, is_local
from .providers import ProviderError, list_models
from .store import ROOT, Store, data_home, hold_folder

UI = pathlib.Path(__file__).resolve().parent / "ui"
STATIC = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/styles.css": ("styles.css", "text/css; charset=utf-8"),
    "/vendor/lucide.min.js": ("vendor/lucide.min.js", "text/javascript; charset=utf-8"),
}
LOCAL_HOSTS = {"127.0.0.1", "localhost"}


def provider_view(engine, models):
    """Every provider as the interface may see it: ready or not, why, its models, and never the key itself."""
    out = []
    for pid, spec in CATALOG.items():
        ready, why = engine.provider_ready(pid)
        if ready and pid not in models and not spec["models"]:
            try:  # once per daemon run, so a restart does not hide a ready provider's models
                models[pid] = list_models(pid, engine.keys, timeout=3)
            except ProviderError:
                models[pid] = []
        out.append({"id": pid, "label": spec["label"], "kind": spec["kind"], "needs_key": spec["needs_key"],
                    "key_optional": bool(spec.get("key_optional")),
                    "local": bool(spec["editable_url"] and is_local(engine.keys.settings(pid)["base_url"])),
                    "editable_url": spec["editable_url"], "free": bool(spec.get("free")), "ready": ready,
                    "why": "" if ready else why, "models": models.get(pid) or list(spec["models"]),
                    **engine.keys.public(pid)})
    return out
POLL_SECONDS, PING_SECONDS = 2.0, 15.0
MAX_BODY = 1_000_000


def make_handler(store, engine, bus):
    models = {}  # provider id -> the model ids it reported on its last check

    class Handler(BaseHTTPRequestHandler):
        server_version = "autolab"

        def log_message(self, fmt, *args):
            pass

        def _send(self, status, body, content_type):
            data = body if isinstance(body, bytes) else body.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def _json(self, status, obj):
            self._send(status, json.dumps(obj), "application/json")

        def _attachment(self, name, data, content_type):
            safe = re.sub(r"[^A-Za-z0-9._-]", "_", name) or "download"
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Disposition", f'attachment; filename="{safe}"')
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def _local(self):
            host = (self.headers.get("Host") or "").rsplit(":", 1)[0].strip("[]")
            if host not in LOCAL_HOSTS:
                return False
            origin = self.headers.get("Origin")
            return origin is None or urlparse(origin).hostname in LOCAL_HOSTS

        def do_GET(self):
            if not self._local():
                return self._json(403, {"error": "non-local request"})
            url = urlparse(self.path)
            if url.path in STATIC:
                name, content_type = STATIC[url.path]
                return self._send(200, (UI / name).read_bytes(), content_type)
            if url.path == "/api/events":
                return self._events()
            parts = [unquote(p) for p in url.path.split("/") if p]
            query = {k: v[-1] for k, v in parse_qs(url.query).items()}
            try:
                if parts == ["api", "providers"]:
                    return self._json(200, provider_view(engine, models))
                if parts == ["api", "roles"]:
                    return self._json(200, org.load_roles(engine.data))
                if parts == ["api", "compute"]:
                    return self._json(200, {"settings": compute.load_settings(engine.data),
                                            "choices": compute.choices(engine.data)})
                if parts == ["api", "skills"]:
                    return self._json(200, org.skills(engine.data))
                if parts == ["api", "labs"]:
                    return self._json(200, engine.labs())
                if len(parts) == 3 and parts[:2] == ["api", "labs"]:
                    return self._json(200, engine.lab(parts[2]))
                if len(parts) == 4 and parts[:2] == ["api", "labs"] and parts[3] == "timeline":
                    return self._json(200, engine.timeline(parts[2], query.get("after", 0), query.get("agent"),
                                                           last=query.get("last")))
                if len(parts) == 5 and parts[:2] == ["api", "labs"] and parts[3] == "sources":
                    return self._json(200, engine.source(parts[2], parts[4]))
                if len(parts) == 4 and parts[:2] == ["api", "labs"] and parts[3] == "files":
                    return self._json(200, engine.files(parts[2]))
                if len(parts) == 4 and parts[:2] == ["api", "labs"] and parts[3] == "terminal":
                    return self._json(200, engine.terminal_history(parts[2]))
                if len(parts) == 4 and parts[:2] == ["api", "labs"] and parts[3] == "why":
                    return self._json(200, engine.why_estimate(parts[2], query.get("cycle")))
                if len(parts) == 5 and parts[:2] == ["api", "labs"] and parts[3] == "proof":
                    name, data = engine.proof_bundle(parts[2], parts[4])
                    return self._attachment(name, data, "application/octet-stream")
                if len(parts) > 4 and parts[:2] == ["api", "labs"] and parts[3] == "files":
                    return self._json(200, engine.file(parts[2], "/".join(parts[4:])))
                if len(parts) > 4 and parts[:2] == ["api", "labs"] and parts[3] == "download":
                    name, data = engine.download(parts[2], "/".join(parts[4:]))
                    return self._attachment(name, data, "application/octet-stream")
                if len(parts) == 4 and parts[:2] == ["api", "labs"] and parts[3] == "export":
                    return self._attachment(f"{parts[2]}.zip", engine.export(parts[2]), "application/zip")
                if parts == ["api", "workspaces"]:
                    return self._json(200, store.list())
                if len(parts) == 3 and parts[:2] == ["api", "workspaces"]:
                    return self._json(200, store.workspace(parts[2]))
                if len(parts) == 5 and parts[:2] == ["api", "workspaces"] and parts[3] == "eras":
                    return self._json(200, store.era(parts[2], parts[4]))
            except (KeyError, ValueError):
                return self._json(404, {"error": "not found"})
            self._json(404, {"error": "not found"})

        def do_POST(self):
            if not self._local():
                return self._json(403, {"error": "non-local request"})
            if (self.headers.get("Content-Type") or "").split(";")[0].strip() != "application/json":
                return self._json(415, {"error": "send JSON"})
            length = int(self.headers.get("Content-Length") or 0)
            if length > MAX_BODY:
                return self._json(413, {"error": "body too large"})
            try:
                body = json.loads(self.rfile.read(length) or b"{}")
            except ValueError:
                return self._json(400, {"error": "invalid JSON"})
            parts = [unquote(p) for p in urlparse(self.path).path.split("/") if p]
            try:
                if parts == ["api", "labs"]:
                    lab_id = engine.create_lab(
                        goal=body.get("goal", ""), world=body.get("world", "founder"), model=body.get("model", "dry"),
                        target=body.get("target", "mvp"), independence=body.get("independence", "ask_first"),
                        spend_cap=float(body.get("spend_cap", 5)), cycles=int(body.get("cycles", 2)),
                        key=body.get("key"), compute=str(body.get("compute") or "local"))
                    return self._json(201, {"id": lab_id})
                if parts == ["api", "roles"]:
                    return self._json(200, org.save_roles(engine.data, body.get("roles") or []))
                if parts == ["api", "compute"]:
                    compute.save_settings(engine.data, body.get("ssh", ""), body.get("command", ""))
                    return self._json(200, {"settings": compute.load_settings(engine.data),
                                            "choices": compute.choices(engine.data)})
                if parts == ["api", "roles", "reset"]:
                    return self._json(200, org.save_roles(engine.data, org.default_roles()))
                if len(parts) in (3, 4) and parts[:2] == ["api", "providers"] and parts[2] in CATALOG:
                    pid = parts[2]
                    if len(parts) == 3:
                        engine.keys.update(pid, key=body.get("key"), base_url=body.get("base_url"),
                                           price_in=body.get("price_in"), price_out=body.get("price_out"),
                                           forget=bool(body.get("forget")))
                        models.pop(pid, None)
                    elif parts[3] != "test":
                        return self._json(404, {"error": "not found"})
                    try:
                        models[pid] = list_models(pid, engine.keys)
                        check = {"ok": True, "models": len(models[pid])}
                    except ProviderError as e:
                        check = {"ok": False, "error": str(e)}
                    view = next(p for p in provider_view(engine, models) if p["id"] == pid)
                    return self._json(200, {**view, "check": check})
                if len(parts) == 4 and parts[:2] == ["api", "labs"] and parts[3] == "messages":
                    return self._json(201, {"id": engine.send_message(parts[2], str(body.get("text", "")),
                                                                       body.get("message_id"))})
                if len(parts) == 4 and parts[:2] == ["api", "labs"] and parts[3] == "review":
                    return self._json(200, engine.review(parts[2], body.get("believe"), body.get("fair"),
                                                         body.get("missed", ""), body.get("note", "")))
                if len(parts) == 4 and parts[:2] == ["api", "labs"] and parts[3] == "tests":
                    return self._json(201, engine.record_test(parts[2], body.get("test"), body.get("result"),
                                                              body.get("numbers", ""), body.get("note", "")))
                if len(parts) == 4 and parts[:2] == ["api", "labs"] and parts[3] == "chat":
                    engine.chat(parts[2], body.get("agent"), body.get("text"), body.get("message_id"))
                    return self._json(202, {"ok": True})
                if len(parts) == 4 and parts[:2] == ["api", "labs"] and parts[3] == "operate":
                    engine.operate(parts[2], body.get("budget", 3.0))
                    return self._json(202, {"ok": True})
                if len(parts) == 4 and parts[:2] == ["api", "labs"] and parts[3] == "week":
                    engine.run_week(parts[2], body.get("budget", 3.0))
                    return self._json(202, {"ok": True})
                if len(parts) == 5 and parts[:2] == ["api", "labs"] and parts[3] == "pursuits":
                    engine.pursuit_update(parts[2], parts[4], sent=body.get("sent"), reply=body.get("reply"))
                    return self._json(200, {"ok": True})
                if len(parts) == 4 and parts[:2] == ["api", "labs"] and parts[3] == "deepen":
                    engine.deepen(parts[2], body.get("rounds", 3), body.get("budget", 2.0))
                    return self._json(202, {"ok": True})
                if len(parts) == 4 and parts[:2] == ["api", "labs"] and parts[3] == "terminal":
                    return self._json(200, engine.terminal(parts[2], body.get("cmd")))
                if len(parts) == 4 and parts[:2] == ["api", "labs"] and parts[3] == "why":
                    return self._json(202, engine.why_pick(parts[2], body.get("cycle"), body.get("trials", 2),
                                                           body.get("budget")))
                if len(parts) == 4 and parts[:2] == ["api", "labs"] and parts[3] == "rejudge":
                    engine.rejudge(parts[2], str(body.get("task") or ""), body.get("times", 2))
                    return self._json(202, {"ok": True})
                if len(parts) == 4 and parts[:2] == ["api", "labs"] and parts[3] == "stop":
                    engine.stop(parts[2])
                    return self._json(200, {"ok": True})
                if len(parts) == 3 and parts[:2] == ["api", "approvals"]:
                    return self._json(200, engine.answer(parts[2], str(body.get("answer", ""))))
            except KeyError:
                return self._json(404, {"error": "not found"})
            except (ValueError, TypeError) as e:
                return self._json(400, {"error": str(e)})
            self._json(404, {"error": "not found"})

        def _events(self):
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            seq, runs = bus.seq, store.fingerprint()
            last_poll = last_ping = time.monotonic()
            try:
                self.wfile.write(b"event: hello\ndata: {}\n\n")
                self.wfile.flush()
                while True:
                    for event in bus.since(seq, timeout=1.0):
                        seq = event["seq"]
                        self.wfile.write(f"event: {event['kind']}\ndata: {json.dumps(event)}\n\n".encode())
                    now = time.monotonic()
                    if now - last_poll > POLL_SECONDS:
                        last_poll = now
                        fresh = store.fingerprint()
                        if fresh != runs:
                            runs = fresh
                            self.wfile.write(b"event: workspaces\ndata: {}\n\n")
                    if now - last_ping > PING_SECONDS:
                        last_ping = now
                        self.wfile.write(b": ping\n\n")
                    self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError):
                return

    return Handler


def make_server(port=7341, store=None, engine=None, data_dir=None, mock_delay=0.0):
    data = pathlib.Path(data_dir) if data_dir else data_home()
    data.mkdir(parents=True, exist_ok=True)
    # the port first: the engine resumes or stops the labs that were running as it starts, so a port that another
    # program holds must fail before it
    server = ThreadingHTTPServer(("127.0.0.1", port), BaseHTTPRequestHandler)
    try:
        if engine is None:
            engine = Engine(DB(data / "autolab.db"), Bus(), data, mock_delay=mock_delay)
    except BaseException:
        server.server_close()
        raise
    server.RequestHandlerClass = make_handler(store or Store(), engine, engine.bus)
    server.daemon_threads = True
    server.engine = engine
    return server


def _port_taken(port):
    """What to say when another program holds the port. An older Frontier Autolab, which took no lock, is used or
    stopped, never joined by a second copy on another port."""
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # this computer, never a proxy
        with opener.open(f"http://127.0.0.1:{port}/", timeout=2) as reply:
            page = reply.read(4096)
    except (OSError, ValueError, http.client.HTTPException):  # not a web server at all: an SSH banner, say
        page = b""
    if b"<title>Frontier Autolab</title>" in page:
        return f"Frontier Autolab is already running at http://127.0.0.1:{port}. Open that address, or stop it first."
    return f"Port {port} is in use by another program. Start with --port {port + 1}, or another free port."


def serve(port=7341):
    """One copy per data folder: a second one would resume the labs the first is running, and each would keep its own
    count of the money in flight. Its first line says where it runs, or why it doesn't."""
    data = data_home()
    data.mkdir(parents=True, exist_ok=True)
    note = data / "serving.txt"  # where the running copy is, for a second one to say; the lock is on the folder
    folder = hold_folder(data)
    if folder is None:
        where = (note.read_text().strip() if note.is_file() else "") or "its address isn't written yet"
        raise SystemExit(f"Frontier Autolab is already running on {data}: {where}. Open that address, or stop that "
                         "copy before starting another.")
    try:
        note.write_text("")  # a copy that ended left its address here
        try:
            server = make_server(port, data_dir=data, mock_delay=0.4)  # a dry run paced so a person can watch it work
        except OSError as e:
            if e.errno != errno.EADDRINUSE:
                raise
            raise SystemExit(_port_taken(port)) from None
        where = f"http://127.0.0.1:{server.server_address[1]} (pid {os.getpid()})"
        note.write_text(where + "\n")
        print(f"Frontier Autolab on {where}; Ctrl+C to stop", flush=True)  # flushed: a log file is read while it runs
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.server_close()
    finally:
        if folder >= 0:
            os.close(folder)
