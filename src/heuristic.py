"""Baseline: Earliest-Due-Date (EDD) greedy loading, the way many shops plan by hand.

Week by week, each work centre gives its hours to jobs in due-date order. A job
can only be processed at a stage up to the share its previous stage had reached
by the end of the previous week (same flow rule as the MILP). If a job is
already late or due this week, overtime is used for it.
"""


def edd_schedule(inst):
    J = sorted(inst.smh.index, key=lambda j: (inst.jobs.loc[j, "due_week"], j))
    S, T = inst.stages, inst.weeks
    smh, jobs = inst.smh, inst.jobs
    done = {(j, s): 0.0 for j in J for s in S}               # cumulative hours
    plan, overtime, finish = {}, {(s, t): 0.0 for s in S for t in T}, {}

    for t in T:
        snapshot = dict(done)                                 # progress at end of week t-1
        for k, s in enumerate(S):
            regular_left = inst.capacity[s]
            ot_left = inst.max_overtime[s]
            for j in J:
                if t < jobs.loc[j, "release_week"]:
                    continue
                if k == 0:
                    allowed = smh.loc[j, s]
                else:
                    prev = S[k - 1]
                    allowed = smh.loc[j, s] * snapshot[(j, prev)] / smh.loc[j, prev]
                need = max(0.0, allowed - done[(j, s)])
                if need <= 1e-9:
                    continue
                use = min(need, regular_left)
                regular_left -= use
                urgent = t >= jobs.loc[j, "due_week"] - 1
                extra = min(need - use, ot_left) if urgent else 0.0
                ot_left -= extra
                overtime[(s, t)] += extra
                plan[(j, s, t)] = use + extra
                done[(j, s)] += use + extra
        for j in J:
            if j not in finish and done[(j, S[-1])] >= smh.loc[j, S[-1]] - 1e-6:
                finish[j] = t

    unfinished = [j for j in J if j not in finish]
    if unfinished:
        raise RuntimeError(f"EDD did not finish {unfinished} inside the planning window; "
                           "increase buffer_weeks")
    late = {j: max(0, finish[j] - jobs.loc[j, "due_week"]) for j in J}
    cost = (inst.overtime_cost * sum(overtime.values())
            + sum(jobs.loc[j, "penalty_per_week"] * late[j] for j in J))
    return {"objective": cost, "plan": plan, "overtime": overtime,
            "finish_week": finish, "unfinished": unfinished}
