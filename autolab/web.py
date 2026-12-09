"""Where research agents read the world: the live web, or an offline corpus.

Every page an agent reads is saved under its lab, so a quoted passage can be checked against the
exact text it came from. Dry runs and history worlds use an offline corpus: no network, same answers
every time, and in history no page from after the decision date.
"""

import html
import http.client
import ipaddress
import json
import pathlib
import re
import shutil
import socket
import string
import subprocess
import tempfile
import threading
import time
import urllib.parse
import urllib.request

WORD = re.compile(r"[a-z]{4,}")
# bytes of one dataset an agent may download. lean: a JSON reply is parsed whole, and 15 MB of tiny records peaked
# near 375 MB (12-04 review), so five bets at once could take about 2 GB; CSV rows stop at MAX_ROWS. Upgrade: a
# streaming JSON reader, or a lower limit, if labs run on small machines. A CSV of very wide rows peaked near 42 times
# its size (about 630 MB at the limit, estimated in the second review round).
DATA_LIMIT = 15_000_000


def check_public(url):
    """Refuse any address an agent names that is not on the public internet: this computer, the local network,
    link-local and reserved ranges. A page that tricks an agent must not make the lab read the founder's router or
    the lab's own server. Each connection then goes to the address this check approved (see _opener), so a host that
    changes its answer in between (DNS rebinding) is not followed."""
    # Python 3.9 drops line breaks when it splits an address, and never sends what follows "#", so a line break there
    # reached the judge's evidence list as a forged line (12-04 review, round 2)
    if any(c.isspace() or ord(c) < 32 or ord(c) == 127 for c in url):
        raise ValueError("an address with spaces, line breaks or control characters is not read; URL-encode them")
    parts = urllib.parse.urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise ValueError("only public http and https addresses can be read")
    # urllib decodes a host such as 127.0.0.%31 after this check would have looked up the encoded name (12-04 review)
    if parts.username is not None or "%" in parts.hostname:
        raise ValueError("an address with a user name or an encoded host name is not read")
    public_address(parts.hostname, parts.port or (443 if parts.scheme == "https" else 80))
    return url


def public_address(host, port):
    """The one address a connection to `host` may use: every address the name resolves to must be public, and the
    first is the one connected to."""
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except socket.gaierror as e:
        raise ValueError(f"could not find {host}: {e}") from None
    ips = [ipaddress.ip_address(info[4][0]) for info in infos]
    for ip in ips:
        if not is_public(ip):
            raise ValueError(f"{host} is not a public internet address ({ip}); the lab only reads public sources")
    return str(ips[0])


def sendable(url):
    """An address as it goes on the wire: without its fragment, which is never sent (a text fragment may hold
    spaces), checked, and with letters outside ASCII in its path and query percent-encoded as a browser sends them
    (de.wikipedia.org/wiki/Bücher failed with an "ascii" codec error before 12-04)."""
    url = check_public(url.split("#", 1)[0])
    parts = urllib.parse.urlsplit(url)
    head = f"{parts.scheme}://{parts.netloc}"
    return head + urllib.parse.quote(url[len(head):], safe=string.punctuation)


GLOBAL_UNICAST = ipaddress.ip_network("2000::/3")
NAT64 = ipaddress.ip_network("64:ff9b::/96")


def is_public(ip):
    """On the public internet. Python 3.9 counts IPv6 forms that carry an IPv4 address (6to4 2002::/16, NAT64,
    IPv4-compatible) as global even when that address is 127.0.0.1, so only global unicast IPv6 passes, and the
    IPv4 address inside a mapped, NAT64 or 6to4 one must be public too (an IPv6-only network reaches every IPv4
    site through NAT64)."""
    if ip.version == 6:
        if ip.ipv4_mapped:
            return is_public(ip.ipv4_mapped)
        if ip in NAT64:
            return is_public(ipaddress.IPv4Address(int(ip) & 0xFFFFFFFF))
        if ip not in GLOBAL_UNICAST:
            return False
        if ip.sixtofour:
            return is_public(ip.sixtofour)
    return ip.is_global


# a tag, whose quoted attributes may hold "<" or ">" (onsubmit="return n<5"); no part can run past the next bare "<"
TAG_BODY = r"""(?:[^<>"']|"[^"]*"|'[^']*')"""
FURNITURE = re.compile(rf"(?i)<(script|style|noscript|svg|nav|header|footer|aside|form)\b{TAG_BODY}*>")
TAG = re.compile(rf"<{TAG_BODY}+>")


def _closer(tag, cache={}):
    return cache.setdefault(tag, re.compile(rf"(?i)</{tag}>"))


def pdf_text(raw, timeout=60):
    """A PDF's text through poppler's pdftotext, when it is installed (Homebrew or the system's package manager):
    run on a scratch copy with a time limit, never on the source's own file name."""
    tool = shutil.which("pdftotext")
    if not tool:
        raise ValueError("this source is a PDF, and pdftotext (poppler) is not installed here to read it")
    with tempfile.TemporaryDirectory() as tmp:
        path = pathlib.Path(tmp) / "source.pdf"
        path.write_bytes(raw)
        done = subprocess.run([tool, "-layout", "-q", str(path), "-"], capture_output=True, timeout=timeout)
    if done.returncode != 0:
        raise ValueError("pdftotext could not read this PDF")
    return done.stdout.decode("utf-8", "replace")


def page_text(raw):
    """A page's readable text. Page furniture (menus, headers, footers, forms) is dropped so an agent cannot quote it
    as evidence. Each step runs in one pass: the lazy patterns used before took quadratic time on a page of unclosed
    tags, about 27 minutes for 2 MB with every lab frozen (12-04 review)."""
    # closing tags are found in the page itself, not in a lowercased copy: "İ" lowercases to two characters, which
    # shifted every cut after it (12-04 review, round 2)
    raw = _without_comments(raw)
    kept, pos, unclosed = [], 0, set()
    while True:
        m = FURNITURE.search(raw, pos)
        if not m:
            kept.append(raw[pos:])
            break
        tag = m.group(1).lower()
        close = None if tag in unclosed else _closer(tag).search(raw, m.end())
        if close is None:  # an element that never closes stays, as before; its tag is stripped below
            unclosed.add(tag)
            kept.append(raw[pos:m.end()])
            pos = m.end()
            continue
        kept.append(raw[pos:m.start()] + " ")
        pos = close.end()
    text = TAG.sub(" ", "".join(kept))
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def _without_comments(raw):
    """A page without its HTML comments, in one pass; a comment that never closes stays."""
    kept, pos = [], 0
    while True:
        start = raw.find("<!--", pos)
        end = raw.find("-->", start + 4) if start >= 0 else -1
        if end < 0:
            return "".join(kept) + raw[pos:]
        kept.append(raw[pos:start] + " ")
        pos = end + 3


def title_of(raw):
    """A page's title, found in one pass."""
    m = re.search(rf"(?i)<title{TAG_BODY}*>", raw)
    if not m:
        return None
    close = _closer("title").search(raw, m.end())
    return page_text(raw[m.end():close.start() if close else m.end() + 300])[:200] or None


class OfflineWeb:
    def __init__(self, pages, datasets=None):
        self.pages = dict(pages)  # url -> (title, text)
        self.datasets = dict(datasets or {})  # url -> raw bytes

    def add(self, url, title, text):
        self.pages[url] = (title, text)

    def search(self, query, charge=None):
        words = set(WORD.findall(query.lower()))
        ranked = sorted(self.pages.items(),
                        key=lambda kv: -len(words & set(WORD.findall(f"{kv[1][0]} {kv[1][1]}".lower()))))
        return [{"url": url, "title": title, "snippet": text[:200]} for url, (title, text) in ranked[:5]]

    def fetch(self, url):
        if url not in self.pages:
            raise ValueError(f"{url} is not in the offline corpus")
        return self.pages[url]

    def get_data(self, url):
        if url not in self.datasets:
            raise ValueError(f"{url} is not an offline dataset")
        return self.datasets[url], "text/csv"


def _opener(sockets, deadline):
    """An opener whose connections, redirects included, go only to the address public_address approved, connect
    within the time left before `deadline`, and add their sockets to `sockets` so a watchdog can close them. The
    standard connect tried every address a name has, each with the full timeout, before a watchdog had any socket to
    close (12-04 review, round 3: five silent addresses held a 1-second read for 5 seconds). lean: a proxy set in the
    environment is connected to the same way, so one on this computer or the local network is refused; allow it by
    name if a lab ever runs behind one."""
    def pinned(address, timeout=None, source_address=None):
        host, port = address
        ip = public_address(host, port)
        left = deadline - time.monotonic()
        if left <= 0:
            raise socket.timeout("no time left to connect")
        # the approved address itself, with no second lookup: create_connection looks the address up again and tries
        # each result with the full timeout (12-09, Linux: five results held a 1-second read for 4.9 seconds)
        sock = socket.socket(socket.AF_INET6 if ":" in ip else socket.AF_INET, socket.SOCK_STREAM)
        try:
            sock.settimeout(min(timeout, left) if isinstance(timeout, (int, float)) else left)
            if source_address:
                sock.bind(source_address)
            sock.connect((ip, port))
        except BaseException:
            sock.close()
            raise
        sockets.append(sock)
        return sock

    class HTTP(http.client.HTTPConnection):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self._create_connection = pinned

    class HTTPS(http.client.HTTPSConnection):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self._create_connection = pinned

        def connect(self):  # the TLS socket replaces the plain one, so the watchdog needs it too
            super().connect()
            sockets.append(self.sock)

    class HTTPHandler(urllib.request.HTTPHandler):
        def http_open(self, req):
            return self.do_open(HTTP, req)

    class HTTPSHandler(urllib.request.HTTPSHandler):
        def https_open(self, req):
            return self.do_open(HTTPS, req, context=self._context, check_hostname=self._check_hostname)
    return urllib.request.build_opener(FollowPermanentRedirects, HTTPHandler, HTTPSHandler)


class FollowPermanentRedirects(urllib.request.HTTPRedirectHandler):
    """Python before 3.11 does not follow a 308 (a page that moved for good); follow it like a 307."""

    def http_error_308(self, req, fp, code, msg, headers):
        return self.http_error_302(req, fp, 307, msg, headers)

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        check_public(newurl)  # a public page must not redirect the lab to a local address
        return super().redirect_request(req, fp, code, msg, headers, newurl)


SEARCH_SYSTEM = ('You find web pages for a research agent. Run one web search for the query, then reply with only a '
                 'JSON array of up to 6 objects {"url": ..., "title": ...} for the most relevant primary sources. '
                 'No other text.')


def claude_code_search(query):
    """One search through Claude Code's web search tool, on the person's own Claude login; returns (hits, cost)."""
    from .providers import ClaudeCode
    text, cost = ClaudeCode("claude-haiku-5-5", tools="WebSearch").complete(SEARCH_SYSTEM, f"Search the web for: {query}", 0.10)
    start, end = text.find("["), text.rfind("]")
    try:
        items = json.loads(text[start:end + 1]) if 0 <= start < end else []
    except ValueError:
        items = []
    return [{"url": str(i["url"]), "title": str(i.get("title") or ""), "snippet": ""}
            for i in items if isinstance(i, dict) and str(i.get("url", "")).startswith(("http://", "https://"))][:6], cost


class LiveWeb:
    """Searches through a search service meant for automated use (Anthropic's web search tool on the person's key,
    or Claude Code's on their login), charging each search to the lab; then fetches each page directly and saves
    it, so quotes are checked against the page itself, not a summary."""

    AGENT = "Mozilla/5.0 (compatible; FrontierAutolab research agent)"
    DATA_AGENT = "FrontierAutolab/0.1 (research agent reading public data)"  # Overpass refuses a browser-style agent (12-04)

    def __init__(self, searcher=None):
        self.searcher = searcher or claude_code_search  # searcher(query) -> (hits, cost)

    def search(self, query, charge=None):
        hits, cost = self.searcher(query)
        if charge:
            charge(cost)
        return hits

    def fetch(self, url):
        if not url.startswith(("http://", "https://")):
            raise ValueError("only http and https pages can be fetched")
        url = sendable(url)
        raw = self._get(url)
        return title_of(raw) or url, page_text(raw)

    def _read(self, url, headers, timeout, limit):
        """At most `limit` bytes of a public address and its headers, within `timeout` seconds in all. The socket
        timeout covers each read, so a server sending its headers, chunk sizes or body a few bytes at a time held a
        bet for ever (12-04 review); a watchdog closes every connection of this read at the deadline, whatever it
        waits on. An address the HTTP library refuses or a reply cut short is an error the agent can fix."""
        check_public(url)
        sockets, late, deadline = [], threading.Event(), time.monotonic() + timeout

        def expire():
            late.set()
            for sock in list(sockets):
                try:
                    sock.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
        watchdog = threading.Timer(timeout, expire)
        watchdog.start()
        try:
            req = urllib.request.Request(url, headers=headers)
            with _opener(sockets, deadline).open(req, timeout=timeout) as resp:
                raw, got = resp.read(limit), resp.headers
                # a read of a set amount returns what came, even when the server stopped short of its stated length
                if resp.length and len(raw) < limit:
                    raise http.client.IncompleteRead(raw, resp.length)
        except (http.client.HTTPException, OSError) as e:
            if late.is_set():
                raise ValueError(f"{url[:200]} took longer than {timeout} seconds to send; ask for less") from None
            if isinstance(e, http.client.HTTPException):
                raise ValueError(f"could not read {url[:200]}: {type(e).__name__} {e}; URL-encode spaces and quotes "
                                 "in the address") from None
            raise
        finally:
            watchdog.cancel()
        if late.is_set():  # a reply with no stated length just ends when its socket closes, so it looks whole
            raise ValueError(f"{url[:200]} took longer than {timeout} seconds to send; ask for less")
        return raw, got

    def _get(self, url):
        raw, headers = self._read(url, {"User-Agent": self.AGENT}, 20, 2_000_000)
        return raw.decode(headers.get_content_charset() or "utf-8", "replace")

    def read(self, url, limit=DATA_LIMIT):
        """A source as a claim checker reads it (autolab/claimcheck.py): its text and its raw bytes, whatever it is, a
        page's readable text, a JSON or CSV reply as written, or a PDF's text when pdftotext is installed."""
        raw, headers = self._read(sendable(url), {"User-Agent": self.DATA_AGENT, "Accept": "*/*"}, 60, limit + 1)
        if len(raw) > limit:
            raise ValueError(f"the source is over {limit // 1_000_000} MB")
        kind = headers.get_content_type()
        if kind == "application/pdf" or raw[:5] == b"%PDF-":
            return pdf_text(raw), raw
        text = raw.decode(headers.get_content_charset() or "utf-8", "replace")
        return (page_text(text) if "html" in kind else text), raw

    def get_data(self, url, limit=DATA_LIMIT):
        """A public dataset's raw bytes (JSON or CSV) and its content type, refused past `limit` bytes."""
        raw, headers = self._read(sendable(url), {"User-Agent": self.DATA_AGENT, "Accept": "application/json, text/csv, */*"},
                                  60, limit + 1)
        if len(raw) > limit:
            raise ValueError(f"the dataset is over {limit // 1_000_000} MB; filter it in the address (most data "
                             "services take query parameters) and try again")
        return raw, headers.get_content_type()


DRY_RUN_PAGES = {
    "dryrun://buyers": (
        "Dry-run fixture: buyer interviews",
        "Offline fixture for dry runs, not real research. In twelve interviews, operations leads described the "
        "manual workflow as their most repeated weekly task. Teams reported spending about $1,200 per month on "
        "contractors to keep it running. Roughly 40% of the teams said they would trial a tool within a quarter "
        "if it removed the spreadsheet step. Two buyers said budget sits with the finance lead, not IT."),
    "dryrun://market": (
        "Dry-run fixture: market notes",
        "Offline fixture for dry runs, not real research. The segment has an estimated 18,000 mid-sized firms "
        "in the first target region. Incumbent suites price the comparable module at $45 per seat per month. "
        "Adoption of the enabling technology grew from 12% to 31% of firms over three years. Switching costs "
        "are low when data can be exported as files."),
    "dryrun://competitors": (
        "Dry-run fixture: competitor scan",
        "Offline fixture for dry runs, not real research. Three startups sell adjacent tools; none owns the "
        "verification step. The largest raised $9 million and focuses on enterprise accounts with more than "
        "2,000 employees. Reviews mention slow onboarding, with a median setup time of 6 weeks."),
    "dryrun://unit-economics": (
        "Dry-run fixture: unit economics",
        "Offline fixture for dry runs, not real research. A comparable product reports gross margin of 78% once "
        "hosting is shared. Customer acquisition through partners costs about $900 per account. Payback on "
        "the first year contract is reached in 7 months at the median price."),
}

# lean: one small table, enough for a dry run to exercise query_data end to end; the fixture's name says it is not real
DRY_RUN_DATA = {
    "dryrun://data/fixture-firms.csv": (
        b"firm,segment,region,staff,monthly_spend\n"
        b"Fixture A,mid-sized,north,140,1300\nFixture B,mid-sized,north,95,900\nFixture C,small,north,12,150\n"
        b"Fixture D,mid-sized,south,210,2100\nFixture E,enterprise,south,2400,9000\nFixture F,small,south,8,\n"
        b"Fixture G,mid-sized,east,120,1100\nFixture H,mid-sized,east,180,1600\n"),
}
