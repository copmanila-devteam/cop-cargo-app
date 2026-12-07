"""Model-based recommendations for the Operations Intelligence overview.

Pure functions over the same record dicts the records API returns, so they run
without the database and are easy to test. scikit-learn and numpy do the work;
if they are not installed, build_insights() reports that instead of failing.
All of it runs on this server: no record leaves it.

Three models, each with a minimum-data guard so a thin history never produces
a confident-sounding recommendation:
  1. Anomaly   - IsolationForest over campus-week figures, explained by a robust
                 z-score against the campus's own history.
  2. Forecast  - linear trend on the last weeks of attendance, per campus.
  3. Risk      - logistic regression for "will this booking end up unpaid",
                 reported only if cross-validation shows it beats chance.
"""
import re
from collections import defaultdict
from datetime import date, datetime, timedelta

LATE_RE = re.compile(r"LATE - (\d+) mins")
MIN_WEEKS = 3          # history a campus needs before it is judged against itself
FORECAST_WEEKS = 3     # trailing window for the trend (WoW: 3 weeks)
MIN_RISK_ROWS = 80     # records needed to train the risk model
MIN_MINORITY = 10      # and at least this many of the rarer outcome
MIN_AUC = 0.6          # cross-validated score the risk model must reach
# No class weighting in the risk model, so its probabilities stay comparable to the actual unpaid rates.


def _week_start(day: date) -> date:
    return day - timedelta(days=day.weekday())


def _parse(rec):
    try:
        return datetime.strptime(rec["arrived_at"][:10], "%Y-%m-%d").date()
    except (KeyError, ValueError):
        return None


def _is_unpaid(rec):
    sub = rec.get("subsidy_amount") or 0
    return sub > 0 and (rec.get("amount_released") or 0) < sub


def weekly_table(records):
    """{campus: {week_start: {trips, att, unpaid, late}}} from approved records."""
    out = defaultdict(lambda: defaultdict(lambda: {"trips": 0, "att": 0, "unpaid": 0, "late": 0}))
    for r in records:
        d = _parse(r)
        if not d or not r.get("campus"):
            continue
        w = out[r["campus"]][_week_start(d)]
        w["trips"] += 1
        w["att"] += r.get("members") or 0
        w["unpaid"] += 1 if _is_unpaid(r) else 0
        w["late"] += 1 if LATE_RE.search(r.get("remarks") or "") else 0
    return out


def _series(weeks, key, ordered):
    """Value of `key` for each week in `ordered` (0 where the campus had no trips)."""
    def val(w):
        row = weeks.get(w)
        if not row or not row["trips"]:
            return 0.0
        return {"unpaid_rate": row["unpaid"] / row["trips"], "late_rate": row["late"] / row["trips"],
                "trips": row["trips"], "att": row["att"]}[key]
    return [val(w) for w in ordered]


def _robust_z(history, value):
    import numpy as np
    h = np.asarray(history, dtype=float)
    med = float(np.median(h))
    mad = float(np.median(np.abs(h - med))) * 1.4826
    if mad < 1e-9:  # flat history: fall back to the plain spread, floored so tiny moves don't explode
        mad = max(float(h.std()), 0.05 * max(abs(med), 1.0))
    return (value - med) / mad, med


def anomalies(table, ordered):
    """Campuses whose latest week is unusual for that campus. Needs MIN_WEEKS of history."""
    import numpy as np
    from sklearn.ensemble import IsolationForest
    from sklearn.preprocessing import StandardScaler

    keys = ("att", "trips", "unpaid_rate", "late_rate")
    rows, owners = [], []
    for campus, weeks in table.items():
        active = [w for w in ordered if weeks.get(w, {}).get("trips")]
        if len(active) < MIN_WEEKS:
            continue
        for w in active:
            rows.append([_series({w: weeks[w]}, k, [w])[0] for k in keys])
            owners.append((campus, w))
    if len(rows) < 3 * MIN_WEEKS:
        return []
    X = StandardScaler().fit_transform(np.asarray(rows))
    flags = IsolationForest(n_estimators=200, random_state=0, contamination="auto").fit_predict(X)
    flagged = {o for o, f in zip(owners, flags) if f == -1}

    found = []
    for campus, weeks in table.items():
        active = [w for w in ordered if weeks.get(w, {}).get("trips")]
        if len(active) < MIN_WEEKS:
            continue
        last = active[-1]
        if (campus, last) not in flagged:
            continue
        history = active[:-1]
        best = None
        for k in keys:
            z, med = _robust_z(_series(weeks, k, history), _series(weeks, k, [last])[0])
            if best is None or abs(z) > abs(best[1]):
                best = (k, z, med, _series(weeks, k, [last])[0])
        # Rates from a handful of bookings swing on chance alone: demand a real move on a real sample.
        if best and best[0].endswith("_rate") and (abs(best[3] - best[2]) < 0.10 or weeks[last]["trips"] < 5):
            continue
        if best and abs(best[1]) >= 2:
            found.append({"campus": campus, "week": last.isoformat(), "metric": best[0], "z": best[1],
                          "usual": best[2], "value": best[3]})
    return sorted(found, key=lambda f: -abs(f["z"]))[:3]


def forecasts(table, ordered):
    """Next-week attendance per campus from a linear trend on the trailing weeks."""
    import numpy as np
    from sklearn.linear_model import LinearRegression

    out = []
    for campus, weeks in table.items():
        recent = ordered[-FORECAST_WEEKS:]
        y = np.asarray(_series(weeks, "att", recent))
        if sum(1 for w in recent if weeks.get(w, {}).get("trips")) < MIN_WEEKS:
            continue
        X = np.arange(len(y)).reshape(-1, 1)
        m = LinearRegression().fit(X, y)
        nxt = max(0.0, float(m.predict([[len(y)]])[0]))
        spread = float(np.std(y - m.predict(X)))
        trips = _series(weeks, "trips", recent)
        att_tot, trip_tot = float(y.sum()), float(sum(trips))
        out.append({"campus": campus, "next_attendees": round(nxt), "low": max(0, round(nxt - spread)),
                    "high": round(nxt + spread), "last": int(y[-1]), "slope": float(m.coef_[0]),
                    "avg_group": att_tot / trip_tot if trip_tot else 0.0,
                    "next_groups": round(nxt / (att_tot / trip_tot)) if att_tot and trip_tot else 0})
    return sorted(out, key=lambda f: -f["next_attendees"])


def unpaid_risk(records):
    """Segments (campus, service) with the highest modelled chance of ending unpaid, or None if unreliable."""
    import numpy as np
    from sklearn.feature_extraction import DictVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.model_selection import StratifiedKFold, cross_val_score
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    data = [r for r in records if _parse(r) and r.get("campus")]
    y = np.asarray([1 if _is_unpaid(r) else 0 for r in data])
    if len(data) < MIN_RISK_ROWS or min(int(y.sum()), int(len(y) - y.sum())) < MIN_MINORITY:
        return None

    def feats(r):
        return {"campus=" + r["campus"]: 1, "day=" + (r.get("service_day") or "?"): 1,
                "time=" + (r.get("service_time") or "?"): 1, "members": r.get("members") or 0,
                "subsidy": r.get("subsidy_amount") or 0, "weekday": _parse(r).weekday()}
    rows = [feats(r) for r in data]
    model = make_pipeline(DictVectorizer(sparse=False), StandardScaler(),
                          LogisticRegression(C=0.5, max_iter=500))
    cv = StratifiedKFold(n_splits=3, shuffle=True, random_state=0)
    auc = float(cross_val_score(model, rows, y, cv=cv, scoring="roc_auc").mean())
    if auc < MIN_AUC:
        return {"auc": auc, "segments": []}
    model.fit(rows, y)
    prob = model.predict_proba(rows)[:, 1]
    seg = defaultdict(list)
    for r, p, actual in zip(data, prob, y):
        seg[(r["campus"], r.get("service_day") or "", r.get("service_time") or "")].append((p, actual))
    ranked = [{"campus": c, "day": d, "time": t, "n": len(v), "risk": float(np.mean([p for p, _ in v])),
               "actual": float(np.mean([a for _, a in v]))} for (c, d, t), v in seg.items() if len(v) >= 5]
    return {"auc": auc, "segments": sorted(ranked, key=lambda s: -s["risk"])[:3]}


METRIC_LABEL = {"att": "attendees", "trips": "bookings", "unpaid_rate": "unpaid rate", "late_rate": "late-remark rate"}


def _fmt(metric, v):
    return f"{v * 100:.0f}%" if metric.endswith("_rate") else f"{v:.0f}"


def build_insights(records, today=None, history=None, subsidy_budget=None):
    """Recommendation cards (plus model notes) from approved booking records.

    `records` is the recent window the original models use. `history` is a longer run of the same records
    (a year) for the demand, attendance, membership, allocation and data-quality models; it defaults to `records`.
    """
    try:
        import numpy  # noqa: F401
        import sklearn  # noqa: F401
    except ImportError:
        return {"available": False, "reason": "scikit-learn is not installed on the server.", "insights": [], "notes": []}

    today = today or date.today()
    table = weekly_table(records)
    current = _week_start(today)
    # Leave the running week out: it is incomplete and would always look like a drop.
    last_full = current - timedelta(weeks=1)
    dated = [w for weeks in table.values() for w in weeks if w <= last_full]
    if not dated:
        return {"available": True, "insights": [], "notes": ["Not enough history yet."], "weeks": 0, "records": len(records),
                "last_week": last_full.isoformat()}
    first = min(dated)
    ordered = [first + timedelta(weeks=i) for i in range((last_full - first).days // 7 + 1)]
    table = {c: {w: v for w, v in weeks.items() if w <= last_full} for c, weeks in table.items()}
    train = [r for r in records if (_parse(r) or today) < current]

    insights, notes = [], []
    for a in anomalies(table, ordered):
        up = a["z"] > 0
        bad = (a["metric"] in ("unpaid_rate", "late_rate") and up) or (a["metric"] in ("att", "trips") and not up)
        insights.append({
            "id": f"anomaly-{a['campus']}", "kind": "anomaly", "severity": "high" if bad else "info",
            "title": f"{a['campus']}: unusual {METRIC_LABEL[a['metric']]} last week",
            "detail": f"{_fmt(a['metric'], a['value'])} against a usual {_fmt(a['metric'], a['usual'])} for this campus "
                      f"({abs(a['z']):.1f}× its normal swing). Check the week of {a['week']} before it repeats.",
            "action": {"label": "See that week's records", "view": "records", "filter": {"campus": a["campus"]},
                       "range": {"d0": a["week"], "d1": (date.fromisoformat(a["week"]) + timedelta(days=6)).isoformat()}},
        })
    fc = forecasts(table, ordered)
    from .insights_models import extra_insights  # imported here because that module imports helpers from this one
    extra_cards, extra_notes, demand = extra_insights(history if history is not None else records, today, last_full, subsidy_budget)
    for f in fc:
        better = demand.get(f["campus"])
        if better:
            f.update(better, slope=better["next_attendees"] - f["last"])
    for f in fc[:2]:
        trend = "rising" if f["slope"] > 1 else "falling" if f["slope"] < -1 else "steady"
        insights.append({
            "id": f"forecast-{f['campus']}", "kind": "forecast", "severity": "info",
            "title": f"{f['campus']}: plan for about {f['next_attendees']} attendees next week",
            "detail": f"Trend is {trend}; expected range {f['low']}–{f['high']} (last week {f['last']}). "
                      f"At the recent average of {f['avg_group']:.1f} per group, that is roughly {f['next_groups']} bookings"
                      + (f" ({', '.join(str(v['count']) + ' ' + v['type'] for v in f['vehicles'])})." if f.get("vehicles") else ".")
                      + (f" Model: {f['model']}, typically off by {f['typical_error']}." if f.get("model") else ""),
            "action": {"label": "See the last 3 weeks behind this", "view": "records", "filter": {"campus": f["campus"]},
                       "range": {"d0": (last_full - timedelta(weeks=FORECAST_WEEKS - 1)).isoformat(), "d1": (last_full + timedelta(days=6)).isoformat()}},
            # Structured numbers so each role's dashboard can word the forecast for its own job.
            "data": {"campus": f["campus"], "expected": f["next_attendees"], "low": f["low"], "high": f["high"], "last": f["last"],
                     "avg_group": round(f["avg_group"], 1), "bookings": f["next_groups"], "trend": trend,
                     "model": f.get("model", "Linear trend"), "vehicles": f.get("vehicles", [])},
        })
    for f in fc:
        if f["avg_group"] and f["avg_group"] < 10 and f["next_groups"] >= 3:
            insights.append({
                "id": f"rightsize-{f['campus']}", "kind": "rightsize", "severity": "medium",
                "title": f"{f['campus']}: groups average {f['avg_group']:.1f} members",
                "detail": "Below 10 on average, so smaller vehicles or merged groups may fit next week's bookings better.",
                "action": {"label": "Review small groups", "view": "records", "filter": {"campus": f["campus"], "flag": "small"}},
            })
            break
    risk = unpaid_risk(train)
    if risk is None:
        notes.append("Unpaid-risk model skipped: not enough paid and unpaid history yet.")
    elif not risk["segments"]:
        notes.append(f"Unpaid-risk model skipped: it scored {risk['auc']:.2f}, too close to chance to trust.")
    else:
        for s in risk["segments"][:2]:
            label = " ".join(x for x in (s["campus"], s["day"], s["time"]) if x)
            insights.append({
                "id": f"risk-{label}", "kind": "risk", "severity": "medium",
                "title": f"{label}: highest chance of ending unpaid",
                "detail": f"Modelled risk {s['risk'] * 100:.0f}% over {s['n']} bookings; {s['actual'] * 100:.0f}% were actually unpaid. "
                          f"Confirm release amounts for this slot first (model score {risk['auc']:.2f}).",
                "action": {"label": "Review unpaid subsidies", "view": "records", "filter": {"campus": s["campus"], "flag": "short"}},
            })
    insights.extend(extra_cards)
    notes.extend(extra_notes)
    order = {"high": 0, "medium": 1, "info": 2}
    insights.sort(key=lambda i: order[i["severity"]])
    if not insights:
        notes.append("No unusual weeks, and no segment stands out. Nothing needs a model-based flag right now.")
    return {"available": True, "insights": insights, "notes": notes, "weeks": len(ordered), "records": len(train),
            "last_week": last_full.isoformat()}
