"""
Command Injection Lab - a deliberately vulnerable "ping" web app.

!!! WARNING - INTENTIONALLY VULNERABLE !!!
This application executes OS commands on purpose so students can learn
command injection. NEVER expose it to the internet or run it on a machine
you care about. Run it ONLY inside the provided Docker container, on an
isolated/local network, for training.

4 levels, each harder than the last:
  Level 1 - client-side filtering only (no server validation)
  Level 2 - server-side blacklist of  ;  and  &
  Level 3 - client-side + blacklist of  ;  &  space  and  /
  Level 4 - "blind" injection + blacklist of  ;  &  |  newline
"""

import subprocess
import time
from flask import Flask, render_template, request

app = Flask(__name__)

# How long (seconds) a single ping/command is allowed to run before we kill it.
# Kept generous so sleep-based (time-blind) techniques on level 4 are observable.
CMD_TIMEOUT = 25


# ---------------------------------------------------------------------------
# The intentionally vulnerable core.
# Everything funnels through a shell, which is what makes injection possible.
# ---------------------------------------------------------------------------
def run_ping(host):
    """Run `ping -c 4 <host>` through a shell. Returns (output, seconds)."""
    command = "ping -c 4 " + host          # <-- the vulnerability: string concat into a shell
    start = time.time()
    try:
        completed = subprocess.run(
            command,
            shell=True,                     # <-- shell=True is what lets ; | & $() etc. work
            capture_output=True,
            text=True,
            timeout=CMD_TIMEOUT,
        )
        output = completed.stdout + completed.stderr
        rc = completed.returncode
    except subprocess.TimeoutExpired:
        output = "[!] Command timed out (killed after %ds)." % CMD_TIMEOUT
        rc = -1
    elapsed = time.time() - start
    return output, rc, elapsed


# ---------------------------------------------------------------------------
# Level metadata (shown in the UI).
# ---------------------------------------------------------------------------
LEVELS = {
    1: {
        "title": "Level 1 — Client-side filtering",
        "blurb": "The input box only accepts a valid IPv4 address... in the browser. "
                 "The server trusts whatever actually arrives.",
        "hint": "The validation runs in JavaScript. What happens if the request never "
                "goes through the browser's validation? (Intercept with Burp Suite / "
                "disable JS / use curl and change the value after validation.)",
        "solution": "Bypass the client-side check (Burp Suite 'Intercept', or curl). "
                     "Then inject, e.g.  127.0.0.1; id  or  127.0.0.1; cat flag_level1.txt",
    },
    2: {
        "title": "Level 2 — Blacklist:  ;  and  &",
        "blurb": "Now the server rejects the semicolon (;) and the ampersand (&). "
                 "Those aren't the only way to chain commands...",
        "hint": "A semicolon isn't the only command separator. Think pipes, command "
                "substitution and newlines:  |   ||   $(...)   `...`   %0a",
        "solution": "Use another separator the blacklist forgot, e.g.  "
                     "127.0.0.1 | id   or   127.0.0.1 $(cat flag_level2.txt)",
    },
    3: {
        "title": "Level 3 — Client-side + blacklist:  ;  &  space  /",
        "blurb": "Combines the Level 1 client-side check with a server blacklist that "
                 "now also strips spaces and forward slashes. No spaces, no paths.",
        "hint": "No spaces? Shells have their own separator: ${IFS}. No slash? You can "
                "read files in the current directory by name alone. Example building "
                "blocks:  |   ${IFS}   {cat,flag_level3.txt}",
        "solution": "Bypass client-side (Burp), then e.g.  127.0.0.1|cat${IFS}flag_level3.txt "
                     "  (or  127.0.0.1|{cat,flag_level3.txt} )",
    },
    4: {
        "title": "Level 4 — Blind injection + blacklist:  ;  &  |  newline",
        "blurb": "The hard one. The server blocks ;  &  |  and newlines, AND it never "
                 "shows you command output — you only learn whether the host was "
                 "'reachable'. This is blind command injection.",
        "hint": "No output is returned, so you can't just 'cat' the flag and read it. "
                "Two ideas: (1) confirm injection with a TIME delay — $(sleep 5) or "
                "`sleep 5` — and watch the response get slower. (2) From there, exfiltrate "
                "the flag character-by-character using a time-based boolean oracle "
                "(e.g.  $(if [ \"$(cut -c1 flag_level4.txt)\" = \"F\" ]; then sleep 5; fi) ).",
        "solution": "Confirm:  127.0.0.1 $(sleep 5)   — response takes ~5s longer. "
                     "Then do a time-based blind exfiltration of flag_level4.txt. "
                     "(Command substitution $(...) and backticks survive this blacklist.)",
    },
}


def blocked(host, chars):
    """Return the first blacklisted character found, or None."""
    for c in chars:
        if c in host:
            return c
    return None


@app.route("/")
def index():
    return render_template("index.html", levels=LEVELS)


# --- Level 1 : no server-side validation at all ----------------------------
@app.route("/level/1", methods=["GET", "POST"])
def level1():
    output = None
    if request.method == "POST":
        host = request.form.get("ip", "")
        out, _rc, _elapsed = run_ping(host)        # server trusts the input completely
        output = out
    return render_template("level.html", level=1, meta=LEVELS[1],
                           output=output, client_side=True)


# --- Level 2 : blacklist ; and & -------------------------------------------
@app.route("/level/2", methods=["GET", "POST"])
def level2():
    output = None
    if request.method == "POST":
        host = request.form.get("ip", "")
        bad = blocked(host, [";", "&"])
        if bad:
            output = "[BLOCKED] Illegal character detected: '%s'" % bad
        else:
            out, _rc, _elapsed = run_ping(host)
            output = out
    return render_template("level.html", level=2, meta=LEVELS[2],
                           output=output, client_side=False)


# --- Level 3 : client-side + blacklist ; & space / -------------------------
@app.route("/level/3", methods=["GET", "POST"])
def level3():
    output = None
    if request.method == "POST":
        host = request.form.get("ip", "")
        bad = blocked(host, [";", "&", " ", "/"])
        if bad:
            shown = "space" if bad == " " else "'%s'" % bad
            output = "[BLOCKED] Illegal character detected: %s" % shown
        else:
            out, _rc, _elapsed = run_ping(host)
            output = out
    return render_template("level.html", level=3, meta=LEVELS[3],
                           output=output, client_side=True)


# --- Level 4 : blind + blacklist ; & | newline -----------------------------
@app.route("/level/4", methods=["GET", "POST"])
def level4():
    output = None
    if request.method == "POST":
        host = request.form.get("ip", "")
        bad = blocked(host, [";", "&", "|", "\n", "\r"])
        if bad:
            shown = {"\n": "newline", "\r": "carriage-return"}.get(bad, "'%s'" % bad)
            output = "[BLOCKED] Illegal character detected: %s" % shown
        else:
            _out, rc, _elapsed = run_ping(host)
            # BLIND: never reveal command output. Only reachable / not reachable.
            if rc == 0:
                output = "Host is reachable."
            else:
                output = "Host is unreachable."
    return render_template("level.html", level=4, meta=LEVELS[4],
                           output=output, client_side=False)


if __name__ == "__main__":
    # 0.0.0.0 so it's reachable from the Docker host. Still: LOCAL USE ONLY.
    app.run(host="0.0.0.0", port=5000, debug=False)
