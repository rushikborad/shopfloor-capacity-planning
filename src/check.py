"""Independent feasibility check of a weekly plan (used for both methods)."""


def check_plan(inst, res, tol=1e-3):
    J, S, T = list(inst.smh.index), inst.stages, inst.weeks
    plan = res["plan"]
    x = lambda j, s, t: plan.get((j, s, t), 0.0)
    errors = []
    for j in J:
        for s in S:
            total = sum(x(j, s, t) for t in T)
            if j not in res.get("unfinished", []) and abs(total - inst.smh.loc[j, s]) > 1.0:
                errors.append(f"work content {j}/{s}: {total:.1f} vs {inst.smh.loc[j, s]}")
            for t in T:
                if t < inst.jobs.loc[j, "release_week"] and x(j, s, t) > tol:
                    errors.append(f"before release {j}/{s}/w{t}")
        for k in range(1, len(S)):
            prev, cur = S[k - 1], S[k]
            for t in T:
                cum_cur = sum(x(j, cur, u) for u in T if u <= t) / inst.smh.loc[j, cur]
                cum_prev = sum(x(j, prev, u) for u in T if u <= t - 1) / inst.smh.loc[j, prev]
                if cum_cur > cum_prev + 1e-4:
                    errors.append(f"flow {j}/{cur}/w{t}: {cum_cur:.3f} > {cum_prev:.3f}")
    for s in S:
        for t in T:
            used = sum(x(j, s, t) for j in J)
            if used > inst.capacity[s] + res["overtime"][(s, t)] + 0.5:
                errors.append(f"capacity {s}/w{t}: {used:.1f}")
            if res["overtime"][(s, t)] > inst.max_overtime[s] + 0.5:
                errors.append(f"overtime limit {s}/w{t}")
    return errors
