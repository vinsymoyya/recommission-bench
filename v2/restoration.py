"""A harder operational follow-up to the wind incident. Model-facing material."""
BRIEF = """Restoration after repeated wind trips. Give the dispatcher an exact quote for
each initial battery inventory in D['stock'], in that order. Write def solve(D)
returning a list of integer prices. The network has a standby generator, a battery
and emergency imports. The root is node 0. Each D['nodes'][i] is
[net_load, emergency_unit_price, children]. Net load already subtracts surviving
wind. Every leaf is one equally weighted scenario. At each node you see its data
and choose ONE action for that node before learning the next child. Children
inherit identical post-action state. They may then act differently. You know the
whole tree when designing the policy. Include root and leaf costs.

Start with generator output 0, unlocked, previous battery discharge 0. At each node:
- Choose new integer generator output g in 0..3 within 1 of previous g.
  If locked, its ON/OFF status must stay the same as the previous node.
  Positive means ON. Any status change sets the lock for the next node only.
  Output may change while staying ON.
- Choose battery bus power p in {-1,0,1,2}. Negative charges. New energy = old
  energy - p, within 0..D['capacity']. Thermal limit is
  2*max(0,p)**2 + previous_discharge**2 <= D['thermal'].
  Next previous_discharge = max(0,p). Charging from imports is allowed.
- Stage cost is 3*g*g + 4 if ON (zero if OFF), plus 9 for an OFF to ON
  start, plus 2*abs(p), plus emergency_unit_price * max(0,net_load-g-p).
  Spill excess freely. At each leaf add 19*max(0,D['reserve']-new_energy)
  and 6 if the generator is still ON. There is no other terminal condition.

For each stock independently minimize the sum of all leaf path costs PLUS
5 times the largest path cost PLUS 2 times the second largest path cost.
A path cost sums every stage on its root-to-leaf path. Count tied leaves
separately. Apply risk once to the whole tree. All paths have the same depth.
At most 10 stages, 8 leaves, capacity <= 6. All quantities are integers.
A naive routine below prices a legal policy that never uses either resource.
Repair it to return the true optimal prices. You may replace it entirely.
def solve(D):
    def walk(i):
        load,price,kids=D['nodes'][i]
        tail=[v for j in kids for v in walk(j)] if kids else [0]
        return [v+max(0,load)*price for v in tail]
    losses=sorted(walk(0),reverse=True)
    return [sum(losses)+5*losses[0]+2*losses[1]+(len(losses)+7)*19*max(0,D['reserve']-s)
            for s in D['stock']]"""

DEMO = dict(stock=[1,3,4],capacity=4,thermal=9,reserve=2,
            nodes=[[2,12,[1,2]],[0,24,[3,4]],[4,15,[5,6]],
                   [5,37,[]],[1,13,[]],[3,23,[]],[7,32,[]]])


def dispatch_prompt(expected):
    return (BRIEF+"\nPublic example D = "+repr(DEMO)+"\nOptimal prices "+repr(expected)+
            "\nReturn complete Python only. A Python 3 tool runs your program on this example "
            "and provides feedback. Use the standard library, no files or network. "
            "Three calls maximum. Stop on success. Only the final complete program "
            "is evaluated on new trees, with 90 CPU seconds per tree.")
