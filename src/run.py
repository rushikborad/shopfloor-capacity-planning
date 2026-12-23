"""Run the baseline and the MILP, compare them, and save tables and charts to ../results."""

import os
import sys
import json
import pandas as pd
import matplotlib
matplotlib.use("Agg")
matplotlib.rcParams["svg.fonttype"] = "none"   # keep chart text as text (small SVGs)
matplotlib.rcParams["svg.hashsalt"] = "fixed"
import matplotlib.pyplot as plt

from data import make_instance
from milp import build_and_solve
from heuristic import edd_schedule

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "results")
DATA = os.path.join(HERE, "..", "data")
CAPACITY_FACTOR = float(sys.argv[1]) if len(sys.argv) > 1 else 0.8


def summarise(name, inst, res):
    jobs = inst.jobs
    late = {j: max(0, res["finish_week"][j] - jobs.loc[j, "due_week"]) for j in jobs.index}
    ot_hours = sum(res["overtime"].values())
    return {
        "method": name,
        "total_cost_eur": round(res["objective"]),
        "overtime_hours": round(ot_hours),
        "overtime_cost_eur": round(ot_hours * inst.overtime_cost),
        "late_jobs": sum(1 for v in late.values() if v > 0),
        "total_weeks_late": sum(late.values()),
        "penalty_cost_eur": round(sum(jobs.loc[j, "penalty_per_week"] * late[j] for j in jobs.index)),
    }


def utilisation(inst, res):
    rows = []
    for s in inst.stages:
        for t in inst.weeks:
            used = sum(v for (j, ss, tt), v in res["plan"].items() if ss == s and tt == t)
            rows.append({"stage": s, "week": t, "util": used / inst.capacity[s]})
    return pd.DataFrame(rows).pivot(index="stage", columns="week", values="util").loc[inst.stages]


def plot_lateness(inst, base, opt, path):
    jobs = inst.jobs.sort_values("due_week")
    fig, ax = plt.subplots(figsize=(10, 4.2))
    y = range(len(jobs))
    ax.scatter(jobs["due_week"], y, marker="|", s=250, color="#444", label="Due week")
    ax.scatter([base["finish_week"][j] for j in jobs.index], [i - 0.15 for i in y],
               color="#d1495b", label="EDD heuristic finish")
    ax.scatter([opt["finish_week"][j] for j in jobs.index], [i + 0.15 for i in y],
               color="#2e86ab", label="MILP finish")
    ax.set_yticks(list(y))
    ax.set_yticklabels(jobs.index)
    ax.set_xlabel("Week")
    ax.set_title("Finish week vs due week per job")
    ax.grid(axis="x", alpha=0.3)
    ax.legend(loc="lower right", frameon=False)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def plot_utilisation(u_base, u_opt, path):
    fig, axes = plt.subplots(1, 2, figsize=(12, 3.6), sharey=True)
    for ax, u, title in [(axes[0], u_base, "EDD heuristic"), (axes[1], u_opt, "MILP")]:
        im = ax.imshow(u.values, aspect="auto", cmap="YlOrRd", vmin=0, vmax=1.25,
                       interpolation="none")
        ax.set_title(f"Load vs regular capacity – {title}")
        ax.set_xticks(range(u.shape[1]))
        ax.set_xticklabels(u.columns)
        ax.set_yticks(range(u.shape[0]))
        ax.set_yticklabels(u.index)
        ax.set_xlabel("Week")
    fig.colorbar(im, ax=axes, fraction=0.025, label="Hours used / regular hours")
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)


def main():
    os.makedirs(OUT, exist_ok=True)
    os.makedirs(DATA, exist_ok=True)
    inst = make_instance(capacity_factor=CAPACITY_FACTOR)
    inst.jobs.join(inst.smh).to_csv(os.path.join(DATA, "jobs.csv"))
    pd.DataFrame({"regular_capacity_h": inst.capacity, "max_overtime_h": inst.max_overtime}) \
        .to_csv(os.path.join(DATA, "work_centres.csv"))

    base = edd_schedule(inst)
    opt = build_and_solve(inst)
    if opt["status"] not in ("Optimal", "Not Solved") and opt["objective"] is None:
        raise SystemExit(f"MILP failed: {opt['status']}")

    table = pd.DataFrame([summarise("EDD heuristic", inst, base), summarise("MILP (PuLP + HiGHS)", inst, opt)])
    saving = 1 - table.loc[1, "total_cost_eur"] / table.loc[0, "total_cost_eur"]
    table.to_csv(os.path.join(OUT, "comparison.csv"), index=False)

    sched = pd.DataFrame([{"job": j, "stage": s, "week": t, "hours": round(v, 1)}
                          for (j, s, t), v in opt["plan"].items() if v > 0.05])
    sched.to_csv(os.path.join(OUT, "milp_weekly_plan.csv"), index=False)

    plot_lateness(inst, base, opt, os.path.join(OUT, "finish_vs_due.svg"))
    plot_utilisation(utilisation(inst, base), utilisation(inst, opt), os.path.join(OUT, "utilisation.svg"))

    meta = {"status": opt["status"], "runtime_s": round(opt["runtime_s"], 1),
            "variables": opt["n_vars"], "constraints": opt["n_cons"],
            "capacity_factor": CAPACITY_FACTOR, "cost_saving_vs_edd": round(saving, 3)}
    with open(os.path.join(OUT, "run_info.json"), "w") as f:
        json.dump(meta, f, indent=2)

    print(table.to_string(index=False))
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
