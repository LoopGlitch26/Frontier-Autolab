"""Frontier Autolab's bridge to Tracekit's signer, as Tracekit's quickstart for a custom agent does it.

Autolab starts this under the Python that has Tracekit (`python -I tracekit_bridge.py`), so Autolab itself needs no
package. One bridge holds one Tracekit run. It reads one JSON request per line and answers one JSON line each:

    {"op": "open", "agent": "frontier-autolab", "public_tools": [...]}  -> {"run_id": ..., "public": bool}
    {"op": "decide", "id": call id, "tool": ..., "args": {...}}  -> the signer's decision, as Tracekit gives it
    {"op": "complete", "id": ..., "status": "ok", "result": ...} -> {}
    {"op": "observe", "value": ..., "source": ..., "trust": ...} -> {}
    {"op": "close"}                                              -> {"run_id": ...}

Anything that goes wrong comes back as {"error": "..."}. The bridge decides nothing itself: every decision is the
signer's, and an outage answers by the run's own fail mode, as Tracekit's client does.
"""
import json
import sys

from tracekit.sdk.client import Client, result_field


def main():
    run, send = None, {}  # send: call id -> the decision's send_result, which its complete must honour
    for line in sys.stdin:
        try:
            req = json.loads(line)
            op = req.get("op")
            if op == "open":
                agent, tools = str(req.get("agent") or "frontier-autolab"), req.get("public_tools")
                try:   # public_tools: a run whose context is public (Tracekit's register_run, RPC 30)
                    run = Client().run(agent=agent, **({"public_tools": tools} if tools else {}))
                except Exception as e:  # noqa: BLE001 - a signer before the field refuses it: a plain run, said so
                    if not tools or "public_tools" not in str(e):
                        raise
                    run, tools = Client().run(agent=agent), None
                out = {"run_id": run.run_id, "public": bool(tools)}
            elif run is None:
                out = {"error": "no run open"}
            elif op == "decide":
                out = run.decide(req["id"], req["tool"], req["args"])
                send[req["id"]] = out.get("send_result")
            elif op == "complete":
                fields = {"result": result_field(send.pop(req["id"], None), req["result"])} if "result" in req else {}
                run.complete(req["id"], status=req.get("status") or "ok", **fields)
                out = {}
            elif op == "observe":
                run.observe(req["value"], str(req["source"]), trust=req.get("trust") or "untrusted")
                out = {}
            elif op == "close":
                run.close()
                out = {"run_id": run.run_id}
            else:
                out = {"error": f"unknown op {op!r}"}
        except Exception as e:  # noqa: BLE001 - every failure goes back to the engine, which says it in the lab
            out = {"error": f"{type(e).__name__}: {e}"[:1000]}
        sys.stdout.write(json.dumps(out, default=str) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
