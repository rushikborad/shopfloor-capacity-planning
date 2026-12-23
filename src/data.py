"""Synthetic but realistic data for a pressure-vessel fabrication shop.

Each job (a vessel or heat exchanger) passes through five work centres in a
fixed order. Work content is given in standard man-hours (SMH), the way an
industrial engineering department estimates it from time and method studies.
"""

from dataclasses import dataclass, field
import numpy as np
import pandas as pd

STAGES = ["Cutting", "Rolling", "Welding", "NDT", "Assembly"]

# Share of a job's total SMH spent at each stage (welding dominates in vessel work).
STAGE_SHARE = np.array([0.10, 0.12, 0.45, 0.13, 0.20])

# Regular weekly capacity (man-hours) per work centre, and max overtime per week.
REGULAR_CAPACITY = {"Cutting": 260, "Rolling": 300, "Welding": 1150, "NDT": 330, "Assembly": 520}
MAX_OVERTIME_SHARE = 0.25          # overtime limited to 25 % of regular hours
OVERTIME_COST = 38.0               # EUR per overtime man-hour (premium over regular)


@dataclass
class Instance:
    jobs: pd.DataFrame                       # job, product, total_smh, due_week, penalty_per_week
    smh: pd.DataFrame                        # rows = jobs, columns = stages
    weeks: list = field(default_factory=list)
    capacity: dict = field(default_factory=dict)
    max_overtime: dict = field(default_factory=dict)
    overtime_cost: float = OVERTIME_COST
    stages: list = field(default_factory=lambda: list(STAGES))


def make_instance(n_jobs: int = 18, n_weeks: int = 16, seed: int = 7,
                  capacity_factor: float = 1.0, buffer_weeks: int = 4) -> Instance:
    """n_weeks = order book (all due dates fall inside it); the plan runs
    buffer_weeks longer so that late jobs can still be finished and costed."""
    rng = np.random.default_rng(seed)
    products = rng.choice(["Pressure vessel", "Heat exchanger", "Column section", "Reactor shell"],
                          size=n_jobs, p=[0.4, 0.3, 0.2, 0.1])
    size_by_product = {"Pressure vessel": 900, "Heat exchanger": 1300,
                       "Column section": 1700, "Reactor shell": 2600}
    total = np.array([size_by_product[p] * rng.uniform(0.7, 1.3) for p in products]).round(-1)

    # Jobs arrive spread over the horizon; due dates follow work content plus slack.
    release = np.sort(rng.integers(0, n_weeks // 2, size=n_jobs))
    lead = np.ceil(total / 450).astype(int) + rng.integers(2, 5, size=n_jobs)
    due = np.minimum(release + lead, n_weeks - 1)
    penalty = (total * rng.uniform(0.9, 1.6, size=n_jobs)).round(-1)  # EUR per week late (LD clause)

    noise = rng.uniform(0.85, 1.15, size=(n_jobs, len(STAGES)))
    share = STAGE_SHARE * noise
    share = share / share.sum(axis=1, keepdims=True)
    smh = pd.DataFrame((total[:, None] * share).round(0), columns=STAGES,
                       index=[f"J{i+1:02d}" for i in range(n_jobs)])

    jobs = pd.DataFrame({
        "job": smh.index, "product": products, "total_smh": smh.sum(axis=1).values,
        "release_week": release, "due_week": due, "penalty_per_week": penalty,
    }).set_index("job")

    cap = {s: REGULAR_CAPACITY[s] * capacity_factor for s in STAGES}
    max_ot = {s: cap[s] * MAX_OVERTIME_SHARE for s in STAGES}
    return Instance(jobs=jobs, smh=smh, weeks=list(range(n_weeks + buffer_weeks)),
                    capacity=cap, max_overtime=max_ot)


if __name__ == "__main__":
    inst = make_instance()
    print(inst.jobs)
    load = inst.smh.sum() / (pd.Series(inst.capacity) * 16)
    print("\nAverage load vs regular capacity over the 16-week order book:\n", load.round(2))
