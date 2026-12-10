# Install Frontier Autolab: steps for an AI agent

You are an AI agent helping a person install and use Frontier Autolab, an app in which a team of AI agents turns a goal
into a researched, judged and built startup, or into a checked answer to one question, and proves every claim it
makes. Follow these steps in order. Before each step that installs or starts something, tell the person in one line
what you are about to do.

## Rules

- Install nothing system-wide and never use `sudo`. Everything goes in one virtual environment in the person's home.
- Never ask for, read, type or store an API key or password. The person connects a model in the app themselves.
- Spend no money without the person's yes: a real model costs money; the offline model (`dry`) is free.
- Do not edit the person's shell profile or anything outside `~/.autolab-env` and `~/.autolab`.

## 1. Check what is there

```sh
python3 --version   # 3.9 or later
```

If Python is missing or older than 3.9, stop and tell the person what to install (python.org or their package
manager). Do not install it yourself.

## 2. Install

Ask the person first, in one line: "I'll install Frontier Autolab from PyPI into its own environment,
~/.autolab-env. OK?" Then, after their yes:

```sh
python3 -m venv ~/.autolab-env
~/.autolab-env/bin/pip install --upgrade "frontier-autolab>=0.2.1"
```

It needs nothing beyond Python. If pip finds no version of `frontier-autolab`, install from GitHub instead (needs
git): `~/.autolab-env/bin/pip install --upgrade "git+https://github.com/Cygnux-Labs/Frontier-Autolab"`. A safety
layer (your own permission system, or a policy tool such as Tracekit) may hold an install: show the person the hold's
message and how to approve it, and after they approve, run the identical command again. Never reword the command to
get past a hold. If the install does not finish, stop here and tell the person why.

If the person prefers a checkout, `git clone` the repository and run `python3 -m autolab ...` inside it instead of
`~/.autolab-env/bin/autolab ...`.

## 3. Check it works, for free

```sh
~/.autolab-env/bin/autolab ask "How many mid-sized firms are in the first target region?"
```

This answers one question on the offline model (about 10 seconds, $0). It prints JSON: `"status": "completed"` and a
list of `claims`, each a quote found word for word in a saved source. If it fails, show the person the last lines of
the error and stop.

## 4. Start the app

Start it so it keeps running after your step ends: with your own background-run tool if you have one, or else

```sh
mkdir -p ~/.autolab
nohup ~/.autolab-env/bin/autolab serve < /dev/null > ~/.autolab/serve.log 2>&1 &   # this computer only
```

After a few seconds, read the line it printed that starts with `Frontier Autolab` or `Port` (your tool's output, or
`~/.autolab/serve.log`). Go by that line only: another program may answer on the port.

- `Frontier Autolab on http://127.0.0.1:7341 (pid N); ...`: it runs. Tell the person to open that address (or open it
  for them if they ask), and how to stop it: `kill N`.
- `Frontier Autolab is already running ...`: the person already has it running. Use the address the line gives and
  start nothing else.
- `Port 7341 is in use by another program. ...`: start it again with `--port 7342` and read that line again.
- No such line: show the person the last lines and stop.

## 5. Show the person how to use it

Tell them, in short:

1. **New lab**: type a goal (for example "find and build a SaaS for independent dental clinics"), keep **Dry run**, and
   start. The whole loop runs offline in a few minutes and costs nothing; dry-run scores are marked as not real.
2. **Providers**: connect a model themselves. Claude Code works if `claude` is installed and signed in; or an
   Anthropic, OpenAI, Gemini or OpenRouter key; or a local model server.
3. A real lab takes a spend cap. It asks before spending more, and before any outward step such as a message to a
   customer.

One question from the terminal, answered with proof, on a real model (ask the person first: it spends up to
`--budget` dollars):

```sh
~/.autolab-env/bin/autolab ask "How many earthquakes of magnitude 6 or more did the USGS record worldwide in 2025?" \
    --model claude-code:claude-sonnet-5-5 --budget 2
```

## Optional

- **Docker** (Docker Desktop, or colima on a Mac) lets research agents run scripts over whole datasets in a container.
  Suggest it only if the person wants that; the app works without it.
- **Tracekit** (https://github.com/Cygnux-Labs/Tracekit) signs every action of each stage.

## Update or remove

```sh
~/.autolab-env/bin/pip install --upgrade frontier-autolab   # update
rm -rf ~/.autolab-env                                      # remove the app
```

The person's labs and keys are in `~/.autolab`; remove that only if they ask.

More: [install.md](install.md) (what runs on the computer and what leaves it), [the README](../README.md).
