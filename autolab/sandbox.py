"""A script an agent writes, run by code in a container: no network, nothing of this computer (its files, processes,
terminals or environment), a read-only system and a work folder in the container's own memory that is gone when it
ends. Its one way out is a pipe to Autolab, which fetches public URLs for it (each decided and signed like any fetch)
and saves every reply with its sha256, so anyone can run the script again on the saved replies and get the same answer.

12-07: a question asked how many 2025 Hacker News titles contain "GPT-5"; the answer needed all 301,501 titles of the
year read by script, and question mode could only count within one search's rows. The first version ran the script
under macOS's sandbox-exec; an adversarial review found that a same-user process can still signal Autolab, read
terminals and read other processes' startup environment (where API keys live), which sandbox-exec cannot stop. A
container in a virtual machine (Docker on macOS runs one) shares none of that.

lean: needs Docker and the image below, already pulled (Autolab never downloads one); without them the tool says so.
Upgrade: Tracekit Box (a micro-VM per job and a signed bundle of what ran in it) on a Linux KVM host.
"""
import ast
import io
import json
import math
import operator
import os
import pathlib
import queue
import re
import secrets
import socket
import subprocess
import tarfile
import threading
import time

IMAGE = "python:3.12-slim-bookworm"
WALL_S = 900                 # the whole run, downloads included
CPU_S = 300                  # the script's own computing
MAX_FETCHES = 1_000
MAX_BYTES = 500_000_000      # downloaded in one run
WORK_BYTES = 500_000_000     # the container's work folder, in its memory
MEMORY_BYTES = 2_000_000_000  # the container's memory, its work folder included
MAX_OUTPUT = 10_000_000      # what it may print
KEEP = 4_000                 # characters of what it printed shown back

# the script's side of the pipe, written beside it as box.py
HELPER = '''"""Autolab's box: the script's one way out. get(url) returns a public URL's bytes, fetched, decided and saved by
Autolab; answer(value, what) gives the script's result, once."""
import json as _json
import os as _os

_IN = _os.fdopen(int(_os.environ["AUTOLAB_BOX_IN"]), "rb", buffering=0)
_OUT = _os.fdopen(int(_os.environ["AUTOLAB_BOX_OUT"]), "wb", buffering=0)


def _ask(message):
    _OUT.write(_json.dumps(message).encode() + b"\\n")
    head = _json.loads(_IN.readline() or b'{"error": "Autolab closed the box"}')
    if not head.get("ok"):
        raise RuntimeError(head.get("error") or "refused")
    body, left = [], head.get("bytes", 0)
    while left:
        chunk = _IN.read(left)
        if not chunk:
            raise RuntimeError("the reply was cut short")
        body.append(chunk)
        left -= len(chunk)
    return b"".join(body)


def get(url):
    return _ask({"get": url})


def get_text(url):
    return get(url).decode("utf-8", "replace")


def get_json(url):
    return _json.loads(get(url))


def answer(value, what=""):
    _ask({"answer": value, "what": what})
'''

# The container's first process (PID 1): takes the script and box.py from the pipe, starts the script as its child
# (pipes to it as fds 3 and 4, its own prints to stderr), and relays between the two, taking in Autolab's replies as
# they come whether or not the script reads them. A reply left unread in the container's input wedged Docker itself,
# past `docker kill` (12-07 review); the script can't stop this relay, since no process in a container can signal its
# PID 1, and it is not dumpable, so the script can neither trace it nor open its pipes through /proc (round 3: one
# read of /proc/1/fd/0 crashed it). It says "started" before the script runs, so a script's own exit code can't pass
# for Docker failing to start; and it holds the time limit, so it holds even when Autolab is gone.
LAUNCH = """import json, os, select, signal, sys, time
signal.signal(signal.SIGINT, signal.SIG_DFL)
deadline = time.monotonic() + %d
buf = b""
while b"\\n" not in buf:
    chunk = os.read(0, 65536)
    if not chunk:
        sys.exit(2)
    buf += chunk
line, _, rest = buf.partition(b"\\n")
head = json.loads(line)
os.makedirs("/job/work")
for name in ("script.py", "box.py"):
    with open("/job/" + name, "w") as f:
        f.write(head[name])
os.write(1, b'{"started": true}\\n')
r_rep, w_rep = os.pipe()
r_msg, w_msg = os.pipe()
pid = os.fork()
if pid == 0:
    os.dup2(r_rep, 3)
    os.dup2(w_msg, 4)
    for fd in {r_rep, w_rep, r_msg, w_msg} - {3, 4}:
        os.close(fd)
    os.set_inheritable(3, True)
    os.set_inheritable(4, True)
    os.dup2(os.open("/dev/null", os.O_RDONLY), 0)
    os.dup2(2, 1)
    os.chdir("/job/work")
    os.environ.update(AUTOLAB_BOX_IN="3", AUTOLAB_BOX_OUT="4", HOME="/job/work")
    os.execv(sys.executable, [sys.executable, "-E", "-s", "-B", "/job/script.py"])
os.close(r_rep)
os.close(w_msg)
import ctypes
ctypes.CDLL(None).prctl(4, 0, 0, 0, 0)
for fd in (0, 1, w_rep, r_msg):
    os.set_blocking(fd, False)
to_script, to_autolab, ins, script_out, code = bytearray(rest), bytearray(), True, True, None
while code is None or script_out or to_autolab:
    if time.monotonic() > deadline:
        os.kill(pid, signal.SIGKILL)
        os._exit(137)
    reads = ([0] if ins else []) + ([r_msg] if script_out else [])
    writes = ([w_rep] if to_script and code is None else []) + ([1] if to_autolab else [])
    r, w, _ = select.select(reads, writes, [], 0.5)
    if 0 in r:
        try:
            data = os.read(0, 65536)
            ins = bool(data)
            to_script += data
        except BlockingIOError:
            pass
    if r_msg in r:
        try:
            data = os.read(r_msg, 65536)
            script_out = bool(data)
            to_autolab += data
        except BlockingIOError:
            pass
    if w_rep in w:
        try:
            del to_script[:os.write(w_rep, to_script[:65536])]
        except BlockingIOError:
            pass
        except OSError:
            to_script.clear()
    if 1 in w:
        try:
            del to_autolab[:os.write(1, to_autolab[:65536])]
        except BlockingIOError:
            pass
        except OSError:
            to_autolab.clear()
            script_out = False
    if code is None:
        done, status = os.waitpid(pid, os.WNOHANG)
        if done:
            code = os.waitstatus_to_exitcode(status)
            code = 128 - code if code < 0 else code
os._exit(code)
"""
_docker = []   # the docker command that answers, found once


def _find_docker():
    """`docker`, or `docker --context <name>` for the first context whose engine answers (colima's, for one)."""
    if _docker:
        return _docker[0]
    tries = [["docker"]]
    try:
        names = subprocess.run(["docker", "context", "ls", "--format", "{{.Name}}"], capture_output=True, text=True,
                               timeout=10).stdout.split()
        tries += [["docker", "--context", n] for n in names]
    except (OSError, subprocess.TimeoutExpired):
        return None
    for cmd in tries:
        try:
            if subprocess.run(cmd + ["version", "--format", "{{.Server.Version}}"], capture_output=True,
                              timeout=10).returncode == 0:
                _docker.append(cmd)
                return cmd
        except (OSError, subprocess.TimeoutExpired):
            pass
    return None


def image_id(image=IMAGE):
    """The local image's id (sha256:...), which a claim names so its re-run uses the same Python; None without it."""
    cmd = _find_docker()
    if not cmd:
        return None
    try:
        done = subprocess.run(cmd + ["image", "inspect", "--format", "{{.Id}}", image], capture_output=True, text=True,
                              timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return done.stdout.strip() if done.returncode == 0 else None


def problem():
    """Why scripts can't run here, or None when they can."""
    if not _find_docker():
        return "compute needs Docker (on macOS, Docker Desktop or colima), and no Docker engine answers here"
    if not image_id():
        return f"compute needs the {IMAGE} image; the person pulls it once with: docker pull {IMAGE}"
    return None


HOST = socket.gethostname()
_FOLD = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
         ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod, ast.Pow: operator.pow}
_WHOLE = re.compile(r"\s*-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?\s*")


def _folded(node):
    """A constant-only expression's value (a number, or a string that is one), or None."""
    if isinstance(node, ast.Constant) and not isinstance(node.value, bool):
        v = node.value
        return float(v) if isinstance(v, str) and _WHOLE.fullmatch(v) else v if isinstance(v, (int, float)) else None
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        v = _folded(node.operand)
        return (-v if isinstance(node.op, ast.USub) else v) if isinstance(v, (int, float)) else None
    if isinstance(node, ast.BinOp) and type(node.op) in _FOLD:
        a, b = _folded(node.left), _folded(node.right)
        small = not isinstance(node.op, ast.Pow) or (isinstance(a, (int, float)) and abs(a) < 1e6 and
                                                     isinstance(b, (int, float)) and abs(b) <= 64)
        if isinstance(a, (int, float)) and isinstance(b, (int, float)) and abs(b) < 1e6 and small:
            try:
                return _FOLD[type(node.op)](a, b)
            except (ArithmeticError, ValueError, OverflowError):
                return None
    return None


def written_numbers(script, urls=()):
    """The numbers a script spells out itself, read from its code (any spelling, 3.74e2 or 0x176, a sum of constants,
    a string that is a number; never digits inside a name or a comment), and those in the URLs it fetched (round 3 of
    the review: `(370 + 4) if d else 0` and a query echoed back by a search passed a check of the text). A speed bump,
    not proof: the script and its URLs are shown beside its number for that."""
    found = set()
    try:
        tree = ast.parse(script)
    except (SyntaxError, ValueError):
        tree = None
    for node in ast.walk(tree) if tree else ():
        v = _folded(node)
        if isinstance(v, (int, float)) and math.isfinite(v):
            found.add(float(v))
    for url in urls:
        found |= {float(t) for t in re.findall(r"\d+(?:\.\d+)?", url)}
    return found


class Stop(Exception):
    """Raised by a fetch to end the run there, with its reason (a Tracekit hold: round 3 of the review saw a script
    retry a held fetch 200 times, each a hold the person never saw)."""


def _number(text):
    raise ValueError("a number in a message is at most 100 digits")


def _leftovers(cmd):
    """Removes containers this module started from processes that are gone: a crash or a restart of Autolab leaves
    its container running (12-07 review), and the deadline inside it is only the backstop."""
    try:
        listed = subprocess.run(cmd + ["ps", "-a", "--filter", "label=autolab.box", "--filter",
                                       f"label=autolab.host={HOST}", "--format",
                                       '{{.ID}} {{.Label "autolab.pid"}}'], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return
    for cid, _, pid in (line.partition(" ") for line in listed.stdout.splitlines()):
        try:
            os.kill(int(pid), 0)
            continue   # its Autolab is still running it
        except ProcessLookupError:
            pass
        except (ValueError, PermissionError):
            continue
        try:
            subprocess.run(cmd + ["rm", "-f", cid], capture_output=True, timeout=30)
        except (OSError, subprocess.TimeoutExpired):
            pass


_running = threading.BoundedSemaphore(2)   # 2 GB each in a VM of a few GB (12-07 review: five at once could not fit)
_cleaned = []


TESTS_S = 120


def run_tests(code_dir, timeout=TESTS_S):
    """A built product's tests in a container like a script's: no network, nothing of this computer mounted (the code
    goes in as a tar stream, links never sent), a read-only system and an unprivileged user, its time and its printed
    output capped, at most two containers at once. Returns {"ran", "passed", "output"}, as a run on this computer does
    (engine._run_tests)."""
    docker, image = _find_docker(), image_id()
    if not docker or not image:   # gone since the plan was made (12-09 review: an approval can wait hours)
        return {"ran": 0, "passed": False, "output": f"The tests did not run: {problem() or 'Docker did not answer'}."}
    root = pathlib.Path(code_dir)

    def own(member):   # a symbolic or hard link could be any file of the person's: never sent
        path = root / pathlib.PurePosixPath(member.name).relative_to("code") if member.name != "code" else root
        try:
            linked = os.lstat(path).st_nlink > 1 and not member.isdir()
        except OSError:
            linked = True
        return None if member.issym() or member.islnk() or linked else member
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tar:
        tar.add(str(root), arcname="code", filter=own)
    if buf.tell() > 50_000_000:
        return {"ran": 0, "passed": False, "output": "The code is over 50 MB, so its tests did not run."}
    name = f"autolab-tests-{secrets.token_hex(6)}"
    inner = (f"tar -x -m -f - && cd code && timeout -s KILL {int(timeout)} python -I -B -m unittest discover -s tests "
             "-t . > /tmp/out 2>&1; code=$?; tail -c 20000 /tmp/out; exit $code")
    cmd = docker + ["run", "--rm", "-i", "--name", name, "--label", "autolab.box=1", "--label",
                    f"autolab.pid={os.getpid()}", "--label", f"autolab.host={HOST}", "--log-driver", "none",
                    "--pull", "never", "--network", "none", "--read-only", "--cap-drop", "ALL", "--security-opt",
                    "no-new-privileges", "--user", "65534:65534", "--pids-limit", "128", "--memory",
                    f"{MEMORY_BYTES // 1_000_000}m", "--memory-swap", f"{MEMORY_BYTES // 1_000_000}m", "--cpus", "2",
                    "--ulimit", f"cpu={CPU_S}", "--ulimit", "nofile=256",
                    "--tmpfs", "/app:rw,size=500m,mode=1777", "--tmpfs", "/tmp:rw,size=64m,mode=1777",
                    "--workdir", "/app", image, "sh", "-c", inner]
    with _running:
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        stopped = []

        def stop(why):
            if not stopped:
                stopped.append(why)
            try:
                subprocess.run(docker + ["kill", name], capture_output=True, timeout=20)
            except (OSError, subprocess.TimeoutExpired):
                pass
            proc.kill()

        def feed():   # tar reads the whole stream before any test runs, so nothing is left unread
            try:
                proc.stdin.write(buf.getvalue())
                proc.stdin.close()
            except (OSError, ValueError):
                pass
        threading.Thread(target=feed, daemon=True).start()
        timer = threading.Timer(timeout + 30, stop, [f"past {timeout} seconds"])
        timer.start()
        # read a chunk at a time and keep the end: a test can write to the container's output directly, past its
        # own `tail` (12-09 review: 5 MB reached Autolab's memory)
        kept, total = b"", 0
        for chunk in iter(lambda: proc.stdout.read(65536), b""):
            total += len(chunk)
            kept = (kept + chunk)[-20_000:]
            if total > MAX_OUTPUT:
                stop(f"over {MAX_OUTPUT:,} bytes of output")
                break
        timer.cancel()
        try:
            code = proc.wait(timeout=60)
        except subprocess.TimeoutExpired:
            stop("it did not end")
            code = proc.wait()
    output = kept.decode("utf-8", "replace")[-4000:]
    if stopped:
        return {"ran": 0, "passed": False, "output": output + f"\nThe tests were stopped: {stopped[0]}."}
    if code == 137:
        output += f"\nThe tests were stopped: past {timeout} seconds or {MEMORY_BYTES // 1_000_000} MB of memory."
    ran = re.search(r"Ran (\d+) tests?", output)
    count = int(ran.group(1)) if ran else 0
    return {"ran": count, "passed": code == 0 and count > 0, "output": output}


def run(script, fetch, image=None):
    """Runs `script` in a new container from `image` (an id; by default the local IMAGE), handing it
    `fetch(url) -> bytes` through the pipe; whatever `fetch` raises goes back to the script as a refusal. Returns
    {"answer", "what", "error", "printed", "fetches", "image", "unavailable"}; error is None when the script ran to its
    end and answered, and unavailable is True when it could not run here at all (no Docker, no image)."""
    cmd, image = _find_docker(), image or image_id()
    out = {"answer": None, "what": "", "error": None, "fetches": 0, "image": image, "printed": "", "unavailable": False}
    if not cmd or not image:
        return {**out, "error": problem() or f"the image {IMAGE} is not here", "unavailable": True}
    if not _cleaned:
        _cleaned.append(True)
        _leftovers(cmd)
    with _running:
        return _run(cmd, script, fetch, image, out)


def _run(docker, script, fetch, image, out):
    name = f"autolab-box-{secrets.token_hex(6)}"
    cmd = docker + [
        "run", "--rm", "-i", "--name", name, "--label", "autolab.box=1", "--label", f"autolab.pid={os.getpid()}",
        "--label", f"autolab.host={HOST}",
        "--log-driver", "none", "--pull", "never", "--network", "none", "--read-only",
        "--cap-drop", "ALL", "--security-opt", "no-new-privileges", "--user", "65534:65534", "--pids-limit", "64",
        "--memory", f"{MEMORY_BYTES // 1_000_000}m", "--memory-swap", f"{MEMORY_BYTES // 1_000_000}m", "--cpus", "2",
        "--ulimit", f"cpu={CPU_S}", "--ulimit", "nofile=256",
        "--tmpfs", f"/job:rw,size={WORK_BYTES // 1_000_000}m,mode=1777", "--tmpfs", "/tmp:rw,size=64m,mode=1777",
        image, "python", "-E", "-s", "-B", "-c", LAUNCH % (WALL_S + 60)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    stopped, printed, total, sent = [], [b""], [0], [0]
    asked, replies = queue.Queue(), queue.Queue(maxsize=1)   # at most one reply waits in memory beside the one written

    def stop(why):
        if not stopped:
            stopped.append(why)
        try:
            subprocess.run(docker + ["kill", name], capture_output=True, timeout=20)
        except (OSError, subprocess.TimeoutExpired):
            pass
        proc.kill()   # the docker client too, so every pipe to the container closes

    # each pipe has its own reader or writer (12-07 review: one thread writing a reply the script never read, while
    # the script filled the other pipe, hung the run and wedged the container past `docker kill`)
    def read_asked():
        for line in iter(lambda: proc.stdout.readline(100_000), b""):
            sent[0] += len(line)
            if sent[0] > MAX_OUTPUT:
                stop(f"it sent over {MAX_OUTPUT:,} bytes of messages")
                break
            asked.put(line)
        asked.put(None)

    def write_replies():
        broken = False
        while True:
            data = replies.get()
            if data is None:
                break
            if not broken:
                try:
                    proc.stdin.write(data)
                    proc.stdin.flush()
                except (OSError, ValueError):
                    broken = True   # keep taking replies, so nothing waits on this thread
        try:
            proc.stdin.close()
        except (OSError, ValueError):
            pass

    def read_prints():   # what the script prints, its last KEEP characters kept, all of it counted
        for chunk in iter(lambda: proc.stderr.read(65536), b""):
            total[0] += len(chunk)
            printed[0] = (printed[0] + chunk)[-KEEP * 4:]
            if total[0] > MAX_OUTPUT:
                stop(f"it printed over {MAX_OUTPUT:,} bytes")

    def watch():
        start = time.monotonic()
        while proc.poll() is None:
            if time.monotonic() - start > WALL_S:
                return stop(f"it ran past {WALL_S} s")
            time.sleep(0.5)

    threads = [threading.Thread(target=f, daemon=True) for f in (read_asked, write_replies, read_prints, watch)]
    for t in threads:
        t.start()
    downloaded, bad, started = 0, 0, False
    replies.put(json.dumps({"script.py": script, "box.py": HELPER}).encode() + b"\n")
    try:
        for line in iter(asked.get, None):
            if stopped:   # what it sent after a stop is not read (12-07: a flood took a minute to wade through)
                break
            if not started:   # the relay's first line, before the script exists
                started = line == b'{"started": true}\n'
                continue
            body, fetching = b"", False
            try:
                msg = json.loads(line, parse_int=lambda s: int(s) if len(s) <= 100 else _number(s))
                if not isinstance(msg, dict):
                    raise ValueError("a message is a JSON object")
                if "answer" in msg:
                    value = msg["answer"]
                    if out["answer"] is not None:
                        raise ValueError("the script answers once")
                    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                        raise ValueError("answer takes a finite number")
                    out["answer"], out["what"] = value, str(msg.get("what") or "")[:300]
                elif isinstance(msg.get("get"), str):
                    if out["fetches"] >= MAX_FETCHES or downloaded >= MAX_BYTES:
                        raise ValueError(f"a run downloads at most {MAX_FETCHES:,} replies and "
                                         f"{MAX_BYTES // 1_000_000} MB")
                    out["fetches"] += 1
                    fetching = True
                    body = fetch(msg["get"])
                    downloaded += len(body)
                else:
                    raise ValueError('a message is {"get": url} or {"answer": number, "what": text}')
                head = {"ok": True, "bytes": len(body)}
            except Stop as e:
                stop(str(e))
                break
            except Exception as e:  # noqa: BLE001 - every refusal goes back to the script, as text
                head, body = {"ok": False, "error": f"{type(e).__name__}: {e}"[:2000]}, b""
                bad += not fetching   # box.py never sends a malformed message; a script writing its own does
                if bad > 50:
                    stop("it sent over 50 messages that box.py would not")
                    break
            replies.put(json.dumps(head).encode() + b"\n" + body)
    finally:
        replies.put(None)
    try:
        code = proc.wait(timeout=WALL_S + 120)
    except subprocess.TimeoutExpired:
        stop("it did not end")
        code = proc.wait()
    for t in threads:
        t.join(timeout=30)
    if stopped:   # Docker removes a killed container after its client has gone; the run ends once it has
        for _ in range(40):
            try:
                if not subprocess.run(docker + ["ps", "-aq", "--filter", f"name=^/{name}$"], capture_output=True,
                                      text=True, timeout=10).stdout.strip():
                    break
            except (OSError, subprocess.TimeoutExpired):
                break
            time.sleep(0.5)
    out["printed"] = printed[0].decode("utf-8", "replace")[-KEEP:]
    if stopped:
        out["error"] = f"the script was stopped: {stopped[0]}"
    elif not started:   # Docker itself failed: no image, no engine (a script's own exit code comes after "started")
        out["error"] = f"the container could not start (Docker exit {code}): {out['printed'][-300:]}"
        out["unavailable"] = True
    elif code == 137:
        out["error"] = (f"the script was stopped: it was killed, over its {MEMORY_BYTES // 1_000_000} MB of memory or "
                        "its time")
    elif code:
        out["error"] = f"the script exited with code {code}"
    elif out["answer"] is None:
        out["error"] = "the script ended without calling box.answer(number, what)"
    return out
