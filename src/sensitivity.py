"""What-if: how do cost, overtime and lateness react when shop capacity changes?

Answers the planner's question "what is one more welder worth?" by re-solving the
MILP for several capacity levels and comparing with the EDD baseline.
"""

import os
import pandas as pd
import matplotlib
matplotlib.use("Agg")
matplotlib.rcParams["svg.fonttype"] = "none"
matplotlib.rcParams["svg.hashsalt"] = "fixed"
import matplotlib.pyplot as plt

from data import make_instance
from milp import build_and_solve
from heuristic import edd_schedule
from check import check_plan

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results")


def main():
    rows = []
    for f in [0.70, 0.75, 0.80, 0.90, 1.00]:
        inst = make_instance(capacity_factor=f)
        base, opt = edd_schedule(inst), build_and_solve(inst)
        assert not check_plan(inst, opt), check_plan(inst, opt)[:3]
        assert not check_plan(inst, base), check_plan(inst, base)[:3]
        late_opt = sum(max(0, opt["finish_week"][j] - inst.jobs.loc[j, "due_week"]) for j in inst.jobs.index)
        late_base = sum(max(0, base["finish_week"][j] - inst.jobs.loc[j, "due_week"]) for j in inst.jobs.index)
        rows.append({"capacity_factor": f, "edd_cost_eur": round(base["objective"]),
                     "milp_cost_eur": round(opt["objective"]), "milp_status": opt["status"],
                     "edd_weeks_late": late_base, "milp_weeks_late": late_opt,
                     "milp_overtime_h": round(sum(opt["overtime"].values())),
                     "runtime_s": round(opt["runtime_s"], 1)})
        print(rows[-1])
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(OUT, "sensitivity.csv"), index=False)

    fig, ax = plt.subplots(figsize=(7, 4))
    ax.plot(df["capacity_factor"] * 100, df["edd_cost_eur"] / 1000, "o-", color="#d1495b", label="EDD heuristic")
    ax.plot(df["capacity_factor"] * 100, df["milp_cost_eur"] / 1000, "o-", color="#2e86ab", label="MILP")
    ax.set_xlabel("Regular capacity (% of base staffing)")
    ax.set_ylabel("Overtime + late-delivery cost (k EUR)")
    ax.set_title("Cost of the 16-week plan vs shop capacity")
    ax.grid(alpha=0.3)
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "sensitivity.svg"))


if __name__ == "__main__":
    main()
