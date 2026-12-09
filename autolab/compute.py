"""Where an MVP's tests run: this computer, isolated (the default, in engine._run_tests); a machine of the person's
own over SSH, such as a GPU workstation or a rented server from any cloud; or a command of their own that runs the
tests anywhere else (Docker with GPUs, a cloud job runner, a cluster scheduler). Autolab names no vendor: the person
brings the machine.

SSH runs with BatchMode, so it never prompts: it uses the person's own SSH setup and Autolab never sees a password or
key. The copy on the remote machine is always deleted afterwards, even after a failure.
"""

import json
import pathlib
import re
import shlex
import subprocess
import tarfile
import tempfile

TEST_COMMAND = "python3 -m unittest discover -s tests -t ."
HOST_RE = re.compile(r"^[A-Za-z0-9._-]+@[A-Za-z0-9.-]+(:[0-9]{1,5})?$")
SSH_OPTS = ["-o", "BatchMode=yes", "-o", "ConnectTimeout=15"]


def check_compute(compute):
    """'local', 'ssh:user@host[:port]' or 'command:<template with {dir}>'; refuses anything else."""
    if compute == "local":
        return compute
    kind, _, value = compute.partition(":")
    if kind == "ssh" and HOST_RE.match(value):
        return compute
    if kind == "command" and "{dir}" in value and shlex.split(value):
        return compute
    raise ValueError("compute is local, ssh:user@host (optionally :port), or command:<a command using {dir}>")


def load_settings(data_dir):
    path = pathlib.Path(data_dir) / "compute.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {"ssh": "", "command": ""}


def save_settings(data_dir, ssh="", command=""):
    """The person's own machine (an SSH address) and their own run command; either may be empty."""
    ssh, command = str(ssh or "").strip(), str(command or "").strip()
    if ssh and not HOST_RE.match(ssh):
        raise ValueError("The SSH address should look like you@your-machine, or you@your-machine:2222 for another port.")
    if command and "{dir}" not in command:
        raise ValueError("Your command needs {dir} where the MVP's code folder goes.")
    if command:
        check_compute(f"command:{command}")  # also refuses a quote left open
    settings = {"ssh": ssh, "command": command}
    (pathlib.Path(data_dir) / "compute.json").write_text(json.dumps(settings), encoding="utf-8")
    return settings


def choices(data_dir):
    """What the New lab form offers under "Run the MVP on"."""
    s = load_settings(data_dir)
    out = [{"id": "local", "label": "This computer", "detail": "Isolated: a throwaway home folder, no keys, 2-minute limit"}]
    if s["ssh"]:
        out.append({"id": f"ssh:{s['ssh']}", "label": f"My machine, {s['ssh']}", "detail": "Over SSH, with your own setup"})
    if s["command"]:
        out.append({"id": f"command:{s['command']}", "label": "My own command", "detail": s["command"][:120]})
    return out


def describe(compute):
    kind, _, value = compute.partition(":")
    return {"local": "this computer", "ssh": f"{value} over SSH", "command": "your own command"}[kind]


def parse_tests(output, code):
    ran = re.search(r"Ran (\d+) tests?", output)
    count = int(ran.group(1)) if ran else 0
    return count, code == 0 and count > 0 and "FAILED" not in output


def run_tests_elsewhere(code_dir, compute, lab_id, runner=subprocess.run):
    """Run an MVP's tests on the person's own machine (SSH) or with their own command; returns the local run's shape
    plus where it ran."""
    kind, _, value = check_compute(compute).partition(":")
    if kind == "ssh":
        return _over_ssh(code_dir, value, lab_id, runner)
    if kind == "command":
        return _own_command(code_dir, value, runner)
    raise ValueError("local runs use the engine's isolated runner")


def _result(ran, passed, output, where):
    return {"ran": ran, "passed": passed, "output": output[-4000:], "where": where}


def _over_ssh(code_dir, host, lab_id, runner):
    target, _, port = host.partition(":")
    ssh_opts = SSH_OPTS + (["-p", port] if port else [])
    scp_opts = SSH_OPTS + (["-P", port] if port else [])
    folder = "autolab-" + re.sub(r"[^a-z0-9-]", "-", lab_id.lower())[:40]
    log = []

    def run(cmd, timeout):
        try:
            done = runner(cmd, capture_output=True, text=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            log.append(f"$ {' '.join(cmd[:1] + cmd[-2:])}\n(timed out after {timeout}s)")
            return None
        log.append(f"$ {cmd[0]} ... {cmd[-1]}\n{(done.stdout or '') + (done.stderr or '')}".strip())
        return done

    try:
        with tempfile.TemporaryDirectory() as tmp:
            bundle = f"{tmp}/{folder}.tar"
            with tarfile.open(bundle, "w") as tar:
                tar.add(str(code_dir), arcname=".")
            done = run(["scp", *scp_opts, bundle, f"{target}:{folder}.tar"], 600)
            if done is None or done.returncode != 0:
                return _result(0, False, "\n\n".join(log), f"{host} over SSH")
        done = run(["ssh", *ssh_opts, target,
                    f"mkdir -p {folder} && tar -xf {folder}.tar -C {folder} && cd {folder} && {TEST_COMMAND}"], 900)
        if done is None:
            return _result(0, False, "\n\n".join(log), f"{host} over SSH")
        ran, passed = parse_tests((done.stdout or "") + (done.stderr or ""), done.returncode)
        return _result(ran, passed, "\n\n".join(log), f"{host} over SSH")
    finally:
        run(["ssh", *ssh_opts, target, f"rm -rf {folder} {folder}.tar"], 120)  # always remove our copy


def _own_command(code_dir, template, runner):
    # split first, then fill {dir} into each word, so a folder name can never add words to the command
    cmd = [word.replace("{dir}", str(code_dir)) for word in shlex.split(template)]
    try:
        done = runner(cmd, capture_output=True, text=True, timeout=1800, cwd=str(code_dir))
    except subprocess.TimeoutExpired:
        return _result(0, False, "Your command ran past 30 minutes and was stopped.", "your own command")
    except OSError as e:
        return _result(0, False, f"Your command could not start: {e}", "your own command")
    output = (done.stdout or "") + (done.stderr or "")
    ran, passed = parse_tests(output, done.returncode)
    return _result(ran, passed, output, "your own command")
