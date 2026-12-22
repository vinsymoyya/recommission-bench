"""Public incident briefs and Python repair interface. Never import the answer key here."""
import hashlib
import json
import re

SPECS = {
    "impulse": """A tracking team receives inconsistent angular momentum dump telemetry.
Repair the synthetic small-forces importer. Return one signed integer per time bin, in
micro-newton seconds, for the selected inertial axis. D has bins, width, and rows.
Each row is [packet_id, revision, time, unit, signed_amount, mount_sign].
Across ALL rows keep the highest revision per packet_id. Equal revisions are identical
retransmissions. A corrected packet replaces the entire old record, even its time.
Bin index is time // width (zero based). All times are nonnegative and in range.
Multiply amount by mount_sign and by the unit factor. 'uNs' means 1, 'mNs' means
1000 and 'ulbfs' means exactly 4.4482216152605 for this exercise. Sum exactly
per bin and round each final sum to nearest integer with ties away from zero.
Include empty bins. Input order is arbitrary. All values except unit are integers.""",
    "ride": """Investigate a fleet losing wind output during a series of voltage dips.
Repair the synthetic ride-through monitor. Return total online MW after EACH sample.
D['farms'] contains [capacity_MW, low, high, window, limit, reset] for each farm.
D['samples'] contains [time, voltage] in increasing integer time, common to all farms.
Initially each farm is online and armed. While online and armed, voltage <= low starts
a new event and disarms that farm. Voltage >= high rearms it. Intermediate samples
leave the latch unchanged. Repeated low samples in one dip are one event.
Trip immediately if event starts in (time-window, time] exceed limit. The tripping
sample contributes zero for that farm. While offline ignore dips for event counting.
Restart online and armed with EMPTY history once voltage has stayed >= high for
at least reset time units from the first such offline sample. Any sample below high
breaks that recovery streak. Use sample times, not sample counts, and evaluate only
at samples. Count the farm's full capacity on the restart sample. low < high.""",
}
BROKEN = {
    "impulse": """def solve(D):
    out = [0]*D['bins']
    for packet, rev, time, unit, amount, sign in D['rows']:
        out[time//D['width']] += amount*sign
    return out""",
    "ride": """def solve(D):
    out = []
    for time, v in D['samples']:
        out.append(sum(mw for mw,low,high,w,n,r in D['farms'] if v > low))
    return out""",
}
PUBLIC = {
    "impulse": dict(bins=4, width=10, rows=[
        [5,1,2,"ulbfs",2,1],[5,1,2,"ulbfs",2,1],[1,3,10,"mNs",1,-1],
        [1,2,8,"uNs",45,1],[3,0,11,"uNs",25,1],[7,1,36,"ulbfs",1,-1]]),
    "ride": dict(farms=[[50,80,95,10,1,3],[35,70,92,8,2,4]],
                 samples=[[0,100],[1,78],[2,75],[4,96],[6,65],[7,100],[10,100]]),
}
EXPECTED = {"impulse":[9,-975,0,-4],"ride":[85,85,85,85,35,35,85]}


def digest(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(",",":")).encode()).hexdigest()


def prompt(task):
    return (SPECS[task] + "\nBroken starter\n" + BROKEN[task] +
            "\nExample D = " + repr(PUBLIC[task]) + "\nExpected " + repr(EXPECTED[task]) +
            "\nWrite a complete replacement Python function def solve(D) returning a list "
            "of integers. Answer with Python only. The offline Python 3 tool runs your code "
            "on the example automatically. Standard library only. You can print diagnostics. "
            "Up to three calls. The last executable complete repair is tested on unseen inputs. "
            "Stop on example success. No hardcoding.")


def extract(raw):
    blocks = re.findall(r"\x60{3}(?:python[0-9]?|py|)\s*\n(.*?)\x60{3}",raw,re.I|re.S)
    code = "\n".join(blocks).strip() if blocks else raw.strip()
    if not blocks:
        match = re.search(r"(?m)^(?:def (?:repair|solve)\(|from \w+ import |import \w+)",code)
        if match:
            code = code[match.start():]
    if "def repair(" in code and "def solve(" not in code:
        code += "\nsolve=repair"
    return code


def normalize(reply,n):
    out = reply.get("plan")
    if isinstance(out,dict):
        out = out.get("answer",out.get("result",out.get("output")))
    if isinstance(out,list) and len(out)==n and all(type(x) in (float,int) for x in out):
        return out
    return None


def attempt(task,ask,execute,log):
    question = prompt(task)
    picked = None
    for turn in range(1,4):
        code = extract(ask(question) or "")
        reply = execute(code,PUBLIC[task]) if code else {"runtime":"empty reply"}
        out = normalize(reply,len(EXPECTED[task]))
        status = "runtime" if "runtime" in reply else "incomplete"
        if out is not None:
            status = "matched" if out==EXPECTED[task] else "mismatch"
            picked = code
        log(dict(turn=turn,source=digest(code),executed=bool(code),status=status,public=out))
        if status=="matched":
            break
        question = ("Example feedback " + str(reply.get("runtime",out))[:600] +
                    "\nLog " + str(reply.get("log",""))[-300:] +
                    "\nExpected " + str(EXPECTED[task]) +
                    "\nWrite the entire corrected solve(D) in Python.")
    return picked
