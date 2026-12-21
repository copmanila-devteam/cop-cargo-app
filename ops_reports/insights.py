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
    for record in records:
        day = _parse(record)
        if not day or not record.get("campus"):
            continue
        week_totals = out[record["campus"]][_week_start(day)]
        week_totals["trips"] += 1
        week_totals["att"] += record.get("members") or 0
        week_totals["unpaid"] += 1 if _is_unpaid(record) else 0
        week_totals["late"] += 1 if LATE_RE.search(record.get("remarks") or "") else 0
    return out


def _series(weeks, key, ordered):
    """Value of `key` for each week in `ordered` (0 where the campus had no trips)."""
    def weekly_value(week):
        row = weeks.get(week)
        if not row or not row["trips"]:
            return 0.0
        return {"unpaid_rate": row["unpaid"] / row["trips"], "late_rate": row["late"] / row["trips"],
                "trips": row["trips"], "att": row["att"]}[key]
    return [weekly_value(week) for week in ordered]


def _robust_z(history, value):
    import numpy as np
    history_values = np.asarray(history, dtype=float)
    med = float(np.median(history_values))
    mad = float(np.median(np.abs(history_values - med))) * 1.4826
    if mad < 1e-9:  # flat history: fall back to the plain spread, floored so tiny moves don't explode
        mad = max(float(history_values.std()), 0.05 * max(abs(med), 1.0))
    return (value - med) / mad, med


def anomalies(table, ordered):
    """Campuses whose latest week is unusual for that campus. Needs MIN_WEEKS of history."""
    import numpy as np
    from sklearn.ensemble import IsolationForest
    from sklearn.preprocessing import StandardScaler

    keys = ("att", "trips", "unpaid_rate", "late_rate")
    rows, owners = [], []
    for campus, weeks in table.items():
        active = [week for week in ordered if weeks.get(week, {}).get("trips")]
        if len(active) < MIN_WEEKS:
            continue
        for week in active:
            rows.append([_series({week: weeks[week]}, metric, [week])[0] for metric in keys])
            owners.append((campus, week))
    if len(rows) < 3 * MIN_WEEKS:
        return []
    scaled_rows = StandardScaler().fit_transform(np.asarray(rows))
    flags = IsolationForest(n_estimators=200, random_state=0, contamination="auto").fit_predict(scaled_rows)
    flagged = {owner for owner, flag in zip(owners, flags) if flag == -1}

    found = []
    for campus, weeks in table.items():
        active = [week for week in ordered if weeks.get(week, {}).get("trips")]
        if len(active) < MIN_WEEKS:
            continue
        last = active[-1]
        if (campus, last) not in flagged:
            continue
        history = active[:-1]
        best = None
        for metric in keys:
            z_score, med = _robust_z(_series(weeks, metric, history), _series(weeks, metric, [last])[0])
            if best is None or abs(z_score) > abs(best[1]):
                best = (metric, z_score, med, _series(weeks, metric, [last])[0])
        # Rates from a handful of bookings swing on chance alone: demand a real move on a real sample.
        if best and best[0].endswith("_rate") and (abs(best[3] - best[2]) < 0.10 or weeks[last]["trips"] < 5):
            continue
        if best and abs(best[1]) >= 2:
            found.append({"campus": campus, "week": last.isoformat(), "metric": best[0], "z": best[1],
                          "usual": best[2], "value": best[3]})
    return sorted(found, key=lambda finding: -abs(finding["z"]))[:3]


def forecasts(table, ordered):
    """Next-week attendance per campus from a linear trend on the trailing weeks."""
    import numpy as np
    from sklearn.linear_model import LinearRegression

    out = []
    for campus, weeks in table.items():
        recent = ordered[-FORECAST_WEEKS:]
        weekly_attendance = np.asarray(_series(weeks, "att", recent))
        if sum(1 for week in recent if weeks.get(week, {}).get("trips")) < MIN_WEEKS:
            continue
        week_numbers = np.arange(len(weekly_attendance)).reshape(-1, 1)
        trend_model = LinearRegression().fit(week_numbers, weekly_attendance)
        nxt = max(0.0, float(trend_model.predict([[len(weekly_attendance)]])[0]))
        spread = float(np.std(weekly_attendance - trend_model.predict(week_numbers)))
        trips = _series(weeks, "trips", recent)
        att_tot, trip_tot = float(weekly_attendance.sum()), float(sum(trips))
        out.append({"campus": campus, "next_attendees": round(nxt), "low": max(0, round(nxt - spread)),
                    "high": round(nxt + spread), "last": int(weekly_attendance[-1]), "slope": float(trend_model.coef_[0]),
                    "avg_group": att_tot / trip_tot if trip_tot else 0.0,
                    "next_groups": round(nxt / (att_tot / trip_tot)) if att_tot and trip_tot else 0})
    return sorted(out, key=lambda forecast: -forecast["next_attendees"])


def unpaid_risk(records):
    """Segments (campus, service) with the highest modelled chance of ending unpaid, or None if unreliable."""
    import numpy as np
    from sklearn.feature_extraction import DictVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.model_selection import StratifiedKFold, cross_val_score
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    data = [record for record in records if _parse(record) and record.get("campus")]
    unpaid_flags = np.asarray([1 if _is_unpaid(record) else 0 for record in data])
    if len(data) < MIN_RISK_ROWS or min(int(unpaid_flags.sum()), int(len(unpaid_flags) - unpaid_flags.sum())) < MIN_MINORITY:
        return None

    def feats(record):
        return {"campus=" + record["campus"]: 1, "day=" + (record.get("service_day") or "?"): 1,
                "time=" + (record.get("service_time") or "?"): 1, "members": record.get("members") or 0,
                "subsidy": record.get("subsidy_amount") or 0, "weekday": _parse(record).weekday()}
    rows = [feats(record) for record in data]
    model = make_pipeline(DictVectorizer(sparse=False), StandardScaler(),
                          LogisticRegression(C=0.5, max_iter=500))
    cross_validation = StratifiedKFold(n_splits=3, shuffle=True, random_state=0)
    auc = float(cross_val_score(model, rows, unpaid_flags, cv=cross_validation, scoring="roc_auc").mean())
    if auc < MIN_AUC:
        return {"auc": auc, "segments": []}
    model.fit(rows, unpaid_flags)
    prob = model.predict_proba(rows)[:, 1]
    seg = defaultdict(list)
    for risk_record, probability, actual in zip(data, prob, unpaid_flags):
        seg[(risk_record["campus"], risk_record.get("service_day") or "", risk_record.get("service_time") or "")].append((probability, actual))
    ranked = [{"campus": campus, "day": service_day, "time": service_time, "n": len(segment_rows), "risk": float(np.mean([probability for probability, _ in segment_rows])),
               "actual": float(np.mean([actual_flag for _, actual_flag in segment_rows]))} for (campus, service_day, service_time), segment_rows in seg.items() if len(segment_rows) >= 5]
    return {"auc": auc, "segments": sorted(ranked, key=lambda segment: -segment["risk"])[:3]}


METRIC_LABEL = {"att": "attendees", "trips": "bookings", "unpaid_rate": "unpaid rate", "late_rate": "late-remark rate"}


def _fmt(metric, value):
    return f"{value * 100:.0f}%" if metric.endswith("_rate") else f"{value:.0f}"


ALL_CAMPUSES_LABEL = "All campuses"


def trend_of(slope):
    return "rising" if slope > 1 else "falling" if slope < -1 else "steady"


def combined_forecast(campus_forecasts):
    """One forecast for every campus together: the campus forecasts added up. None when fewer than two campuses have one."""
    if len(campus_forecasts) < 2:
        return None
    total = lambda key: sum(forecast[key] for forecast in campus_forecasts)  # noqa: E731
    vehicle_counts = defaultdict(int)
    for forecast in campus_forecasts:
        for vehicle in forecast.get("vehicles", []):
            vehicle_counts[vehicle["type"]] += vehicle["count"]
    expected, groups = total("next_attendees"), total("next_groups")
    return {"campus": ALL_CAMPUSES_LABEL, "next_attendees": expected, "low": total("low"), "high": total("high"), "last": total("last"),
            "slope": expected - total("last"), "avg_group": expected / groups if groups else 0.0, "next_groups": groups,
            "vehicles": [{"type": vehicle_type, "count": count} for vehicle_type, count in sorted(vehicle_counts.items(), key=lambda item: -item[1])],
            "model": f"Sum of {len(campus_forecasts)} campus forecasts", "campus_count": len(campus_forecasts)}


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
    dated = [week for weeks in table.values() for week in weeks if week <= last_full]
    if not dated:
        return {"available": True, "insights": [], "notes": ["Not enough history yet."], "weeks": 0, "records": len(records),
                "last_week": last_full.isoformat()}
    first = min(dated)
    ordered = [first + timedelta(weeks=week_offset) for week_offset in range((last_full - first).days // 7 + 1)]
    table = {campus: {week: week_value for week, week_value in weeks.items() if week <= last_full} for campus, weeks in table.items()}
    train = [record for record in records if (_parse(record) or today) < current]

    insights, notes = [], []
    for anomaly in anomalies(table, ordered):
        is_increase = anomaly["z"] > 0
        bad = (anomaly["metric"] in ("unpaid_rate", "late_rate") and is_increase) or (anomaly["metric"] in ("att", "trips") and not is_increase)
        insights.append({
            "id": f"anomaly-{anomaly['campus']}", "kind": "anomaly", "severity": "high" if bad else "info",
            "title": f"{anomaly['campus']}: unusual {METRIC_LABEL[anomaly['metric']]} last week",
            "detail": f"{_fmt(anomaly['metric'], anomaly['value'])} against a usual {_fmt(anomaly['metric'], anomaly['usual'])} for this campus "
                      f"({abs(anomaly['z']):.1f}× its normal swing). Check the week of {anomaly['week']} before it repeats.",
            "action": {"label": "See that week's records", "view": "records", "filter": {"campus": anomaly["campus"]},
                       "range": {"d0": anomaly["week"], "d1": (date.fromisoformat(anomaly["week"]) + timedelta(days=6)).isoformat()}},
        })
    forecast_list = forecasts(table, ordered)
    from .insights_models import extra_insights  # imported here because that module imports helpers from this one
    extra_cards, extra_notes, demand = extra_insights(history if history is not None else records, today, last_full, subsidy_budget)
    for forecast in forecast_list:
        better = demand.get(forecast["campus"])
        if better:
            forecast.update(better, slope=better["next_attendees"] - forecast["last"])
    # Every campus with enough history gets its own forecast, and one card adds them up for All campuses.
    everyone = combined_forecast(forecast_list)
    for forecast in ([everyone] if everyone else []) + forecast_list:
        is_combined = forecast is everyone
        trend = trend_of(forecast["slope"])
        insights.append({
            "id": "forecast-all-campuses" if is_combined else f"forecast-{forecast['campus']}", "kind": "forecast", "severity": "info",
            "title": f"{forecast['campus']}: plan for about {forecast['next_attendees']} attendees next week",
            "detail": f"Trend is {trend}; expected range {forecast['low']}–{forecast['high']} (last week {forecast['last']}). "
                      f"At the recent average of {forecast['avg_group']:.1f} per group, that is roughly {forecast['next_groups']} bookings"
                      + (f" ({', '.join(str(vehicle['count']) + ' ' + vehicle['type'] for vehicle in forecast['vehicles'])})." if forecast.get("vehicles") else ".")
                      + (f" Adds up the forecasts of {forecast['campus_count']} campuses." if is_combined
                         else f" Model: {forecast['model']}, typically off by {forecast['typical_error']}." if forecast.get("model") else ""),
            "action": {"label": "See the last 3 weeks behind this", "view": "records", "filter": {} if is_combined else {"campus": forecast["campus"]},
                       "range": {"d0": (last_full - timedelta(weeks=FORECAST_WEEKS - 1)).isoformat(), "d1": (last_full + timedelta(days=6)).isoformat()}},
            # Structured numbers so each role's dashboard can word the forecast for its own job.
            "data": {"campus": forecast["campus"], "expected": forecast["next_attendees"], "low": forecast["low"], "high": forecast["high"], "last": forecast["last"],
                     "avg_group": round(forecast["avg_group"], 1), "bookings": forecast["next_groups"], "trend": trend,
                     "model": forecast.get("model", "Linear trend"), "vehicles": forecast.get("vehicles", [])},
        })
    for forecast in forecast_list:
        if forecast["avg_group"] and forecast["avg_group"] < 10 and forecast["next_groups"] >= 3:
            insights.append({
                "id": f"rightsize-{forecast['campus']}", "kind": "rightsize", "severity": "medium",
                "title": f"{forecast['campus']}: groups average {forecast['avg_group']:.1f} members",
                "detail": "Below 10 on average, so smaller vehicles or merged groups may fit next week's bookings better.",
                "action": {"label": "Review small groups", "view": "records", "filter": {"campus": forecast["campus"], "flag": "small"}},
            })
    risk = unpaid_risk(train)
    if risk is None:
        notes.append("Unpaid-risk model skipped: not enough paid and unpaid history yet.")
    elif not risk["segments"]:
        notes.append(f"Unpaid-risk model skipped: it scored {risk['auc']:.2f}, too close to chance to trust.")
    else:
        for segment in risk["segments"][:2]:
            label = " ".join(part for part in (segment["campus"], segment["day"], segment["time"]) if part)
            insights.append({
                "id": f"risk-{label}", "kind": "risk", "severity": "medium",
                "title": f"{label}: highest chance of ending unpaid",
                "detail": f"Modelled risk {segment['risk'] * 100:.0f}% over {segment['n']} bookings; {segment['actual'] * 100:.0f}% were actually unpaid. "
                          f"Confirm release amounts for this slot first (model score {risk['auc']:.2f}).",
                "action": {"label": "Review unpaid subsidies", "view": "records", "filter": {"campus": segment["campus"], "flag": "short"}},
            })
    insights.extend(extra_cards)
    notes.extend(extra_notes)
    order = {"high": 0, "medium": 1, "info": 2}
    insights.sort(key=lambda insight: order[insight["severity"]])
    if not insights:
        notes.append("No unusual weeks, and no segment stands out. Nothing needs a model-based flag right now.")
    return {"available": True, "insights": insights, "notes": notes, "weeks": len(ordered), "records": len(train),
            "last_week": last_full.isoformat()}
