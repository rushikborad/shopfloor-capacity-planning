"""Time-indexed MILP for weekly capacity planning in a job shop with fixed routings.

Decisions
    x[j,s,t]  man-hours of job j processed at stage s in week t      (continuous >= 0)
    o[s,t]    overtime man-hours at stage s in week t                (0 .. max_overtime)
    d[j,t]    1 if job j is fully finished by the end of week t      (binary)

Constraints
    work content      sum_t x[j,s,t] = SMH[j,s]
    release           x[j,s,t] = 0 for t < release_j
    capacity          sum_j x[j,s,t] <= cap[s] + o[s,t]
    flow / precedence share of stage s done by week t <= share of stage s-1 done by week t-1
                      (a part must leave the previous work centre before the next one starts;
                       one week transfer lag, as on a real fabrication floor)
    completion        cumulative last-stage hours by week t >= SMH[j,last] * d[j,t]
                      d[j,t] <= d[j,t+1],  d[j,T-1] = 1  (everything ships inside the horizon)

Objective
    min  overtime cost * sum o  +  sum_j penalty_j * (weeks late)_j
    where weeks late_j = sum_{t >= due_j} (1 - d[j,t])
"""

import time
import pulp


def build_and_solve(inst, time_limit: int = 120, msg: bool = False):
    J, S, T = list(inst.smh.index), inst.stages, inst.weeks
    last = S[-1]
    smh, jobs = inst.smh, inst.jobs

    m = pulp.LpProblem("shopfloor_capacity_planning", pulp.LpMinimize)
    x = pulp.LpVariable.dicts("x", (J, S, T), lowBound=0)
    o = pulp.LpVariable.dicts("o", (S, T), lowBound=0)
    d = pulp.LpVariable.dicts("done", (J, T), cat="Binary")

    late_weeks = {j: pulp.lpSum(1 - d[j][t] for t in T if t >= jobs.loc[j, "due_week"]) for j in J}
    m += (inst.overtime_cost * pulp.lpSum(o[s][t] for s in S for t in T)
          + pulp.lpSum(jobs.loc[j, "penalty_per_week"] * late_weeks[j] for j in J))

    for j in J:
        rel = jobs.loc[j, "release_week"]
        for s in S:
            m += pulp.lpSum(x[j][s][t] for t in T) == smh.loc[j, s], f"work_{j}_{s}"
            for t in T:
                if t < rel:
                    m += x[j][s][t] == 0
        # flow precedence with one-week lag, written on cumulative fractions
        for k in range(1, len(S)):
            prev, cur = S[k - 1], S[k]
            for t in T:
                cum_cur = pulp.lpSum(x[j][cur][u] for u in T if u <= t)
                cum_prev = pulp.lpSum(x[j][prev][u] for u in T if u <= t - 1)
                m += cum_cur * smh.loc[j, prev] <= cum_prev * smh.loc[j, cur], f"flow_{j}_{cur}_{t}"
        # completion indicators
        for t in T:
            m += pulp.lpSum(x[j][last][u] for u in T if u <= t) >= smh.loc[j, last] * d[j][t]
            if t + 1 in T:
                m += d[j][t] <= d[j][t + 1]
        m += d[j][T[-1]] == 1

    for s in S:
        for t in T:
            m += pulp.lpSum(x[j][s][t] for j in J) <= inst.capacity[s] + o[s][t], f"cap_{s}_{t}"
            m += o[s][t] <= inst.max_overtime[s]

    solver = pulp.HiGHS(msg=msg, timeLimit=time_limit, gapRel=0.005)
    t0 = time.time()
    m.solve(solver)
    runtime = time.time() - t0

    status = pulp.LpStatus[m.status]
    plan = {(j, s, t): x[j][s][t].value() or 0.0 for j in J for s in S for t in T}
    overtime = {(s, t): o[s][t].value() or 0.0 for s in S for t in T}
    finish = {j: next(t for t in T if (d[j][t].value() or 0) > 0.5) for j in J}
    return {
        "status": status, "objective": pulp.value(m.objective), "runtime_s": runtime,
        "plan": plan, "overtime": overtime, "finish_week": finish,
        "n_vars": len(m.variables()), "n_cons": len(m.constraints),
    }
