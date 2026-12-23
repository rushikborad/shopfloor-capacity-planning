# Shop-floor capacity planning with MILP (PuLP + HiGHS)

Weekly production planning for a pressure-vessel fabrication shop, formulated as a
mixed-integer linear program and compared with the Earliest-Due-Date (EDD) loading
that many shops still do by hand in spreadsheets.

The problem comes from my four years as an Industrial Engineer in heavy-equipment
manufacturing (pressure vessels, heat exchangers, column sections), where work
content is planned in **standard man-hours (SMH)** per work centre and capacity
problems are solved with overtime or late deliveries.

## Problem

* 18 jobs (vessels, heat exchangers, columns, reactor shells) with release weeks,
  due weeks and a contractual late-delivery penalty per week.
* 5 work centres in a fixed routing: Cutting → Rolling → Welding → NDT → Assembly.
* Regular weekly capacity per work centre, plus overtime (max 25 % of regular hours,
  EUR 38 per hour premium).
* A part must leave one work centre before the next can work on it (one-week
  transfer lag), so work flows through the shop instead of jumping stages.

**Question for the planner:** how many hours should each job get at each work centre
each week, so that overtime plus late-delivery penalties are as small as possible?

## Model (time-indexed MILP)

| Symbol | Meaning |
|---|---|
| `x[j,s,t] ≥ 0` | man-hours of job *j* at stage *s* in week *t* |
| `o[s,t] ∈ [0, OTmax_s]` | overtime hours at stage *s* in week *t* |
| `d[j,t] ∈ {0,1}` | 1 if job *j* is finished by the end of week *t* |

```
min   c_OT · Σ o[s,t]  +  Σ_j  p_j · Σ_{t ≥ due_j} (1 − d[j,t])

s.t.  Σ_t x[j,s,t] = SMH[j,s]                                   work content
      x[j,s,t] = 0                       for t < release_j        release dates
      Σ_j x[j,s,t] ≤ cap_s + o[s,t]                               capacity
      X[j,s,t] / SMH[j,s] ≤ X[j,s−1,t−1] / SMH[j,s−1]             flow precedence
      X[j,last,t] ≥ SMH[j,last] · d[j,t]                          completion
      d[j,t] ≤ d[j,t+1],   d[j,T] = 1                             monotone, all jobs ship
```

`X` is cumulative hours up to week *t*. The term `Σ_{t ≥ due}(1 − d)` counts weeks late,
so the objective is exactly *overtime cost + penalty × weeks late*.
The plan runs 4 weeks past the 16-week order book so late jobs can still finish and be costed.

Size at the base case: 2,260 variables (360 binary), 2,820 constraints; HiGHS solves it
to optimality in a few seconds.

## Results (80 % of base staffing, the tight case)

| Method | Total cost | Overtime h | Late jobs | Weeks late |
|---|---:|---:|---:|---:|
| EDD heuristic | €12,652 | 156 | 3 | 3 |
| **MILP (PuLP + HiGHS)** | **€4,240** | **0** | 1 | 4 |

**−66 % cost.** The interesting part is *how*: the MILP uses no overtime at all.
It lets one job with a low penalty (J14, €1,060 per week) slip four weeks and keeps
the high-penalty jobs on time, while EDD spends overtime and still delivers three jobs
late. Total weeks late is not the right KPI; cost-weighted lateness is.

![Finish vs due](results/finish_vs_due.svg)
![Utilisation](results/utilisation.svg)

### What is extra capacity worth?

`sensitivity.py` re-solves the model for 70–100 % staffing:

![Sensitivity](results/sensitivity.svg)

At 70–80 % staffing the MILP cuts the cost of the EDD plan by 45–66 %; from about
90 % staffing both plans are free of overtime and penalties. This is the kind of curve
a plant manager uses to decide whether to hire, subcontract welding or accept a new order.

Every plan (MILP and heuristic, all capacity levels) is re-checked by an independent
feasibility checker (`check.py`): work content, release, capacity, overtime limits and flow.

## Run it

```bash
pip install -r requirements.txt
cd src
python run.py 0.8        # base comparison at 80 % staffing → results/
python sensitivity.py    # capacity what-if → results/sensitivity.*
```

## Files

```
src/data.py         synthetic shop data (seeded, reproducible)
src/milp.py         PuLP model, solved with HiGHS
src/heuristic.py    EDD greedy baseline with the same flow rule
src/check.py        independent feasibility check
src/run.py          comparison table, weekly plan CSV, charts
src/sensitivity.py  capacity what-if analysis
data/               generated input (jobs.csv, work_centres.csv)
results/            outputs (CSV, SVG charts, run_info.json)
```

## Limitations and next steps

* Weekly buckets: the model plans load, not the exact sequence within a week.
  A second-stage sequencing model (or CP-SAT in OR-Tools) could schedule each week.
* The MILP has no reward for finishing early, so it plans "just in time"; a small
  earliness or WIP cost would spread risk.
* Deterministic SMH. A next step is robust or scenario-based planning for
  uncertain welding hours and NDT rework.
* Data is synthetic but follows real shop proportions (welding ≈ 45 % of SMH).

*Author: Rushik Borad · M.Sc. Mathematical Modelling, Simulation and Optimization, University of Koblenz*
