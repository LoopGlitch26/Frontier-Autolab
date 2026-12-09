# Running agent-written code: three adversarial reviews

A research agent's script (the compute tool) runs where its only way out is asking the app to fetch a public URL;
each fetch is decided and signed, and every reply is saved with its sha256 so the script can be run again on them.
Each version was reviewed by an independent agent on the strongest model, told to break it with harmless probes;
every high finding below was reproduced before it was fixed. Code: `autolab/sandbox.py`; tests: `tests/test_sandbox.py`.

| Review | Version | High | Medium | Low | What it found |
| --- | --- | --- | --- | --- | --- |
| 1 | macOS `sandbox-exec`, same user | 4 | 4 | 3 | the script could signal any process of the person's (stop the app, kill the signer), read input waiting on a terminal, and read other processes' startup environment through `sysctl` (`KERN_PROCARGS2`), which `sandbox-exec` cannot block even with every `sysctl` read denied; a link planted in the work folder was followed by the export |
| 2 | Docker in a VM, no mounts, script over stdin | 1 | 5 | 4 | the container held; on the app's side, a reply left unread in the container's input wedged Docker past `docker kill`; a container outliving the app; `box.answer(374 if d else 0)` passing the emptied-downloads check; a script's number counted as a second publisher; planted replies trusted; output flooding Docker's log; a Docker outage marking evidence stale |
| 3 | a relay as the container's PID 1 | 0 | 3 | 4 | the isolation held (signals and tracing of PID 1 refused, the in-container deadline kept with the app killed); the literal check beaten by arithmetic; a script exiting 125 to pass for "Docker failed"; repeated signer holds hidden from the person; the relay reachable through `/proc/1/fd` |

**Design consequences.** Isolation needs a boundary the operating-system user doesn't cross (a VM), not a same-user
policy. The input pipe must be drained by a process the script can't stop: a relay as PID 1, which no process in the
container can signal, made non-dumpable. And no check of a script's text proves its number came from its data
(`sum(range(28)) - 4` passes any literal rule), so the number counts only if it changes when the downloads are emptied,
is re-run on the saved downloads before an answer rests on it, and is shown beside its script and URLs.
