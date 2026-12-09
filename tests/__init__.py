# Tests never reach the person's real Tracekit signer: the lab's Tracekit link is off unless a test turns it on with a
# scratch HOME of its own (tests/test_tracekit.py).
import os

os.environ.setdefault("AUTOLAB_TRACEKIT", "0")
# No engine in a test continues paused stages by itself on a clock; the tests of that call Engine._limit_due directly.
os.environ.setdefault("AUTOLAB_AUTO_CONTINUE", "0")
