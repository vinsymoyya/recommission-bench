"""Self-contained model instructions. All constraints refer to toy benchmark units."""
import json
from plant import FIELDS

RULES = {
    "cooling": """Keep the cold store running. q makes ice, z is heat severity.
n = s + q - demand. kW = aux + q*(4 + z - a.cop_bonus) + 2*start <= c.kW.
a.drive_mass + b.tare + 2*max(s,n) <= d.load.""",
    "water": """Supply the header tank. q pumps water, z is extra lift.
n = s + q - demand. H = 5 + z + s + c.friction*q*q.
Only when q > 0 require H <= a.head and q <= c.flow.
b.tare + 3*max(s,n) + aux <= d.load.
kW = aux + ceil(H*q/5) + 2*start.""",
    "power": """Balance a solar microgrid. q buys grid blocks, z is solar yield per panel.
net = q + z*c.panels - demand. No spill. n = s + net. abs(net) <= b.rate.
c.mass + aux <= d.load. kW = aux + 4*q + 2*start <= a.kW.""",
    "gantry": """Clear the loading queue. q lifts crates, z is trolley position on a 10-unit span.
n = s + demand - q. F = 3*q + 1 + start.
F*z*(10-z) <= 10*c.moment.
F*max(z,10-z) + 5*c.mass + 10*(b.tare + max(s,n)) <= 10*d.reaction.
kW = aux + 3*q + 3*start <= a.kW.""",
}


def brief(p):
    fields = "\n".join(f"{letter}: {field}" for letter, field in zip("abcd", FIELDS[p["kind"]]))
    return f"""RecommissionBench | {p['id']} | {p['kind']}
Solve two sequential contracts exactly in this synthetic plant. All indices start at 0.
Each phase selects one row ID from each of the four catalog arrays in order a,b,c,d.
{fields}

Each path is a sequence of hourly rows [demand,z,aux,cut,price].
Give an integer q for each hour of each path. From hour 0 through reveal-1 (inclusive)
q must be identical across all paths within that phase. At hour reveal the full path
becomes known. Reset each path to s=initial and previous q=0. At every hour:
0 <= q <= a.max_q - cut, abs(q - previous q) <= 2.
start = 1 if previous q is 0 and q > 0, otherwise 0.
{RULES[p['kind']]}
Require 0 <= n <= b.capacity. Carry n forward as s and q as previous q.
End every path with s=initial. No end constraint on q.
Hourly fee = price*kW + 7*start + q*q. Operating cost = sum over paths of
weights[path] times the sum of hourly fees on that path. Do not normalize weights.

A. Use paths as issued. Minimize purchase cost of all four items plus operating cost.
Break kit ties lexicographically (smallest list of row IDs). Ignore B when choosing A.
B. Restart with the winning A kit as incumbent. Apply every order.edits tuple
[path,hour,column,new_value] as an absolute replacement to the original paths.
Change the row ID at slot order.recall, keep slot order.locked, and change at most
order.max_changes slots total. All other rows are available. Replan all dispatches.
Minimize revised operating cost plus, for each changed slot j only, the new row's
purchase cost and order.labor[j]. No salvage. Any equally optimal B kit is valid.
In either phase any minimizing feasible dispatch is valid.

Return only JSON with keys A and B. Each value must be an object with exactly
"kit" (four integer row IDs) and "dispatch" (one integer list per path in input
order, {len(p['paths'])} lists of {len(p['paths'][0])} hours). No costs or explanations.
Project data follows.
{json.dumps(p, separators=(',', ':'))}"""
