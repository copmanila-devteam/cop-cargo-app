"""More recommendation models for the Operations Intelligence overview.

Each one is a pure function over the same record dicts as insights.py, so it runs
without the database, on this server only. Every model carries a minimum-data guard
and, where it predicts, a cross-validated score it must reach before it speaks.

  1. Demand forecast   - Ridge or Random Forest on lagged weekly attendance, kept only if it
                         beats a plain "average of the last 3 weeks" in a rolling test.
  2. Attendance model  - logistic regression or gradient boosting: the chance each member rides
                         next week, so reminders and overbooking can be planned.
  3. Subsidy allocation- linear programming (SciPy): settle as many members' bookings as the
                         budget allows, with a fairness floor per campus.
  4. Memberships       - K-Means groups members by engagement; a Random Forest flags who is
                         drifting away. Ridership is the engagement signal.
  5. Data quality      - rule checks (duplicates, invalid tiers) plus Isolation Forest and a
                         drift test, before funds are approved.

Cards carry counts and campus names only, never a member's name.
"""
import logging
from collections import Counter, defaultdict
from datetime import date, timedelta

from .insights import MIN_AUC, MIN_MINORITY, _is_unpaid, _parse, _series, _week_start, weekly_table

logger = logging.getLogger(__name__)

MAX_DEMAND_ERROR_SHARE = 0.5      # a forecast typically off by more than this share of weekly attendance is not worth showing
MIN_ACTIVE_WEEKS_FOR_DEMAND = 16   # weeks with trips a campus needs before the demand model is trained
DEMAND_LAGS = 4                    # previous weeks fed to the demand model
DEMAND_TEST_WEEKS = 4              # most recent weeks held out to test the demand model
VEHICLE_MIX_WEEKS = 8              # weeks of history that decide the vehicle split

ACTIVE_WINDOW_WEEKS = 8            # a member is "regular" if they rode within this many weeks
CHURN_WINDOW_WEEKS = 12            # look-back for engagement figures
CHURN_HORIZON_WEEKS = 4            # "drifted away" = no ride for this many weeks ahead
RECENT_TRAINING_WEEKS = 26         # snapshots used to train the member models
MIN_MEMBER_TRAINING_ROWS = 200
MIN_CAMPUS_RIDERS = 8              # riders a campus needs before its numbers are reported
SEGMENT_COUNT = 3                  # active, seasonal, lapsing
MIN_SEGMENT_MEMBERS = 30
AT_RISK_PROBABILITY = 0.5

SUBSIDY_BACKLOG_WEEKS = 4          # unpaid bookings from this many full weeks are in the pool
FAIRNESS_FLOOR = 0.5               # each campus is guaranteed this share of its proportional budget

QUALITY_WINDOW_WEEKS = 8
MIN_QUALITY_ROWS = 60
DRIFT_RECENT_WEEKS = 4
DRIFT_BASELINE_WEEKS = 12
MIN_DRIFT_ROWS = 20
MIN_DRIFT_EFFECT = 0.35            # Kolmogorov-Smirnov distance that counts as a real shift


def _peso(amount):
    return f"₱{amount:,.0f}"


def _all_weeks(records, last_full_week):
    """Every Monday from the first record's week up to last_full_week."""
    days = [day for day in map(_parse, records) if day]
    if not days:
        return []
    first_week = _week_start(min(days))
    return [first_week + timedelta(weeks=week_offset) for week_offset in range((last_full_week - first_week).days // 7 + 1)]


# ---------------------------------------------------------------- 1. demand forecast

def _vehicle_mix(records, last_full_week):
    """{campus: Counter of vehicle type} over the last VEHICLE_MIX_WEEKS full weeks."""
    since = last_full_week - timedelta(weeks=VEHICLE_MIX_WEEKS - 1)
    mix = defaultdict(Counter)
    for record in records:
        ride_day = _parse(record)
        if ride_day and record.get("campus") and since <= _week_start(ride_day) <= last_full_week:
            mix[record["campus"]][record.get("vehicle_type") or "Unspecified"] += 1
    return mix


def _demand_features(attendance, week_index, week):
    lags = [attendance[week_index - lag] for lag in range(1, DEMAND_LAGS + 1)]
    return [*lags, sum(lags) / DEMAND_LAGS, week.isocalendar()[1], week.month]


def demand_forecasts(history_records, last_full_week):
    """{campus: forecast} for next week from lagged weekly attendance, only where the model beats the naive average."""
    import numpy as np
    from sklearn.base import clone
    from sklearn.ensemble import RandomForestRegressor
    from sklearn.linear_model import Ridge
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    table = weekly_table(history_records)
    ordered_weeks = _all_weeks(history_records, last_full_week)
    next_week = last_full_week + timedelta(weeks=1)
    vehicle_mix = _vehicle_mix(history_records, last_full_week)
    candidates = {
        "Ridge": make_pipeline(StandardScaler(), Ridge(alpha=3.0)),
        "Random Forest": RandomForestRegressor(n_estimators=150, min_samples_leaf=2, random_state=0),
    }
    forecasts = {}
    for campus, weeks in table.items():
        if sum(1 for week in ordered_weeks if weeks.get(week, {}).get("trips")) < MIN_ACTIVE_WEEKS_FOR_DEMAND:
            continue
        attendance = np.asarray(_series(weeks, "att", ordered_weeks))
        trips = np.asarray(_series(weeks, "trips", ordered_weeks))
        week_count = len(ordered_weeks)
        feature_rows = {week_index: _demand_features(attendance, week_index, ordered_weeks[week_index]) for week_index in range(DEMAND_LAGS, week_count)}
        test_indexes = [week_index for week_index in range(week_count - DEMAND_TEST_WEEKS, week_count) if week_index - DEMAND_LAGS >= 8]
        if not test_indexes:
            continue
        errors = {name: [] for name in candidates}
        naive_errors = []
        for test_index in test_indexes:
            train_indexes = list(range(DEMAND_LAGS, test_index))
            train_x = [feature_rows[week_index] for week_index in train_indexes]
            train_y = attendance[train_indexes]
            naive_errors.append(abs(attendance[test_index] - attendance[test_index - 3:test_index].mean()))
            for name, estimator in candidates.items():
                fitted = clone(estimator).fit(train_x, train_y)
                errors[name].append(abs(float(fitted.predict([feature_rows[test_index]])[0]) - attendance[test_index]))
        mean_errors = {name: float(np.mean(values)) for name, values in errors.items()}
        best_name = min(mean_errors, key=mean_errors.get)
        if mean_errors[best_name] >= float(np.mean(naive_errors)) or mean_errors[best_name] > MAX_DEMAND_ERROR_SHARE * float(attendance[-VEHICLE_MIX_WEEKS:].mean()):
            continue
        all_indexes = list(range(DEMAND_LAGS, week_count))
        best_model = clone(candidates[best_name]).fit([feature_rows[week_index] for week_index in all_indexes], attendance[all_indexes])
        expected = max(0.0, float(best_model.predict([_demand_features(np.append(attendance, 0.0), week_count, next_week)])[0]))
        typical_error = mean_errors[best_name]
        recent_attendance, recent_trips = float(attendance[-VEHICLE_MIX_WEEKS:].sum()), float(trips[-VEHICLE_MIX_WEEKS:].sum())
        average_group = recent_attendance / recent_trips if recent_trips else 0.0
        groups = round(expected / average_group) if average_group else 0
        mix = vehicle_mix.get(campus) or Counter()
        mix_total = sum(mix.values())
        vehicles = [{"type": vehicle, "count": max(1, round(groups * count / mix_total))}
                    for vehicle, count in mix.most_common(3)] if groups and mix_total else []
        forecasts[campus] = {
            "next_attendees": round(expected), "low": max(0, round(expected - typical_error)), "high": round(expected + typical_error),
            "next_groups": groups, "avg_group": average_group, "model": best_name, "typical_error": round(typical_error),
            "vehicles": vehicles,
        }
    return forecasts


# ---------------------------------------------------------------- member engagement (models 2 and 4)

def member_weeks(history_records, last_full_week):
    """{cop_id: {"weeks": set of Mondays ridden, "campus": campus of the latest ride}} from passenger lists."""
    members = {}
    latest_ride = {}
    for record in history_records:
        ride_day = _parse(record)
        if ride_day is None or not record.get("campus") or _week_start(ride_day) > last_full_week:
            continue
        for passenger in record.get("passengers") or []:
            member_id = passenger.get("cop_id")
            if not member_id:
                continue
            entry = members.setdefault(member_id, {"weeks": set(), "campus": record["campus"]})
            entry["weeks"].add(_week_start(ride_day))
            if ride_day >= latest_ride.get(member_id, date.min):
                latest_ride[member_id] = ride_day
                entry["campus"] = record["campus"]
    return members


RODE_THIS_WEEK, RIDES_LAST_4, RIDES_LAST_8, RIDES_LAST_12, WEEKS_SINCE_LAST, TENURE_WEEKS, OVERALL_RATE, RECENT_VS_EARLIER = range(8)


def _member_features(ride_weeks, as_of_week):
    """Engagement figures for one member, looking back from as_of_week. None if they had not ridden by then."""
    ride_ages = [(as_of_week - week).days // 7 for week in ride_weeks if week <= as_of_week]
    if not ride_ages:
        return None
    rides_last_4 = sum(1 for age in ride_ages if age < 4)
    rides_last_12 = sum(1 for age in ride_ages if age < CHURN_WINDOW_WEEKS)
    tenure_weeks = max(ride_ages)
    return [1.0 if min(ride_ages) == 0 else 0.0, rides_last_4, sum(1 for age in ride_ages if age < ACTIVE_WINDOW_WEEKS),
            rides_last_12, min(ride_ages), tenure_weeks, len(ride_ages) / (tenure_weeks + 1),
            rides_last_4 / 4 - (rides_last_12 - rides_last_4) / (CHURN_WINDOW_WEEKS - 4)]


def _fit_best_classifier(rows, labels, candidates):
    """Cross-validate each candidate; returns (fitted model, name, AUC) for the best, or (None, None, best AUC) if none reaches MIN_AUC."""
    import numpy as np
    from sklearn.base import clone
    from sklearn.model_selection import StratifiedKFold, cross_val_score

    labels = np.asarray(labels)
    folds = StratifiedKFold(n_splits=3, shuffle=True, random_state=0)
    scores = {name: float(cross_val_score(clone(model), rows, labels, cv=folds, scoring="roc_auc").mean()) for name, model in candidates.items()}
    best_name = max(scores, key=scores.get)
    if scores[best_name] < MIN_AUC:
        return None, None, scores[best_name]
    return clone(candidates[best_name]).fit(rows, labels), best_name, scores[best_name]


def _enough_labelled_rows(labels):
    positives = int(sum(labels))
    return len(labels) >= MIN_MEMBER_TRAINING_ROWS and min(positives, len(labels) - positives) >= MIN_MINORITY


def attendance_outlook(members, ordered_weeks):
    """Per campus: how many of last week's riders are likely to miss next week. (summary list, note)"""
    import numpy as np
    from sklearn.ensemble import GradientBoostingClassifier
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    if len(ordered_weeks) < ACTIVE_WINDOW_WEEKS + 2:
        return [], "Attendance model skipped: not enough weeks of history yet."
    last_week = ordered_weeks[-1]
    rows, labels = [], []
    for as_of_week in ordered_weeks[-RECENT_TRAINING_WEEKS - 1:-1]:
        following_week = as_of_week + timedelta(weeks=1)
        for entry in members.values():
            features = _member_features(entry["weeks"], as_of_week)
            if features and features[RIDES_LAST_8] > 0:
                rows.append(features)
                labels.append(1 if following_week in entry["weeks"] else 0)
    if not _enough_labelled_rows(labels):
        return [], "Attendance model skipped: not enough member history yet."
    candidates = {
        "Logistic Regression": make_pipeline(StandardScaler(), LogisticRegression(max_iter=500)),
        "Gradient Boosting": GradientBoostingClassifier(n_estimators=80, max_depth=2, random_state=0),
    }
    model, model_name, score = _fit_best_classifier(rows, labels, candidates)
    if model is None:
        return [], f"Attendance model skipped: it scored {score:.2f}, too close to chance to trust."
    by_campus = defaultdict(lambda: {"rode_last_week": 0, "expected_misses": 0.0, "to_remind": 0})
    for entry in members.values():
        features = _member_features(entry["weeks"], last_week)
        if not features or features[RODE_THIS_WEEK] == 0:
            continue
        miss_probability = 1.0 - float(model.predict_proba([features])[0][1])
        campus_totals = by_campus[entry["campus"]]
        campus_totals["rode_last_week"] += 1
        campus_totals["expected_misses"] += miss_probability
        campus_totals["to_remind"] += 1 if miss_probability >= AT_RISK_PROBABILITY else 0
    summary = [{"campus": campus, **totals, "model": model_name, "score": score}
               for campus, totals in by_campus.items() if totals["rode_last_week"] >= MIN_CAMPUS_RIDERS]
    return sorted(summary, key=lambda row: -row["expected_misses"]), None


def membership_outlook(members, ordered_weeks):
    """Per campus: members by engagement group and how many are drifting away. (summary list, note)"""
    import numpy as np
    from sklearn.cluster import KMeans
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.preprocessing import StandardScaler

    if len(ordered_weeks) < CHURN_WINDOW_WEEKS + CHURN_HORIZON_WEEKS:
        return [], "Membership groups skipped: not enough weeks of history yet."
    last_week = ordered_weeks[-1]
    pool, pool_features = [], []
    for entry in members.values():
        features = _member_features(entry["weeks"], last_week)
        if features and len(entry["weeks"]) >= 2 and features[WEEKS_SINCE_LAST] <= RECENT_TRAINING_WEEKS:
            pool.append(entry)
            pool_features.append([features[RIDES_LAST_12], features[WEEKS_SINCE_LAST], features[OVERALL_RATE], features[RECENT_VS_EARLIER]])
    if len(pool) < MIN_SEGMENT_MEMBERS:
        return [], "Membership groups skipped: too few repeat riders to group yet."
    scaler = StandardScaler().fit(pool_features)
    clusters = KMeans(n_clusters=SEGMENT_COUNT, n_init=10, random_state=0).fit(scaler.transform(pool_features))
    centres = scaler.inverse_transform(clusters.cluster_centers_)
    lapsing_cluster = int(np.argmax(centres[:, 1]))
    others = [cluster for cluster in range(SEGMENT_COUNT) if cluster != lapsing_cluster]
    active_cluster = max(others, key=lambda cluster: centres[cluster, 0])
    segment_name = {lapsing_cluster: "lapsing", active_cluster: "active"}
    segment_name.update({cluster: "seasonal" for cluster in others if cluster != active_cluster})

    churn_rows, churn_labels = [], []
    for as_of_week in ordered_weeks[-RECENT_TRAINING_WEEKS - CHURN_HORIZON_WEEKS:-CHURN_HORIZON_WEEKS]:
        horizon_weeks = {as_of_week + timedelta(weeks=step) for step in range(1, CHURN_HORIZON_WEEKS + 1)}
        for entry in members.values():
            features = _member_features(entry["weeks"], as_of_week)
            if features and features[RIDES_LAST_12] > 0:
                churn_rows.append(features)
                churn_labels.append(1 if not (horizon_weeks & entry["weeks"]) else 0)
    churn_model, churn_score = None, None
    if _enough_labelled_rows(churn_labels):
        churn_model, _, churn_score = _fit_best_classifier(
            churn_rows, churn_labels, {"Random Forest": RandomForestClassifier(n_estimators=150, min_samples_leaf=5, random_state=0)})
    by_campus = defaultdict(lambda: {"active": 0, "seasonal": 0, "lapsing": 0, "at_risk": 0, "members": 0})
    for entry, label in zip(pool, clusters.labels_):
        campus_totals = by_campus[entry["campus"]]
        campus_totals[segment_name[int(label)]] += 1
        campus_totals["members"] += 1
        features = _member_features(entry["weeks"], last_week)
        if churn_model is not None and features[RIDES_LAST_12] > 0 and segment_name[int(label)] != "lapsing":
            campus_totals["at_risk"] += 1 if churn_model.predict_proba([features])[0][1] >= AT_RISK_PROBABILITY else 0
    summary = [{"campus": campus, **totals, "churn_score": churn_score} for campus, totals in by_campus.items() if totals["members"] >= MIN_CAMPUS_RIDERS]
    note = None if churn_model is not None else "Churn model skipped: not enough or not predictive history, so only the groups are shown."
    return sorted(summary, key=lambda row: -(row["at_risk"] + row["lapsing"])), note


# ---------------------------------------------------------------- 3. subsidy allocation

def subsidy_allocation(history_records, last_full_week, budget=None):
    """Which unpaid bookings to settle first within a budget. None when nothing is unpaid. Needs SciPy."""
    import numpy as np
    from scipy.optimize import linprog

    pool_start = last_full_week - timedelta(weeks=SUBSIDY_BACKLOG_WEEKS - 1)
    in_pool = [record for record in history_records if _parse(record) and pool_start <= _week_start(_parse(record)) <= last_full_week]
    backlog = [record for record in in_pool if _is_unpaid(record) and record.get("campus")]
    if not backlog:
        return None
    released_by_week = defaultdict(float)
    for record in in_pool:
        released_by_week[_week_start(_parse(record))] += record.get("amount_released") or 0
    budget_source = "your set budget"
    if budget is None:
        budget = sum(released_by_week.values()) / SUBSIDY_BACKLOG_WEEKS
        budget_source = f"the recent weekly average released over {SUBSIDY_BACKLOG_WEEKS} weeks"
    if budget <= 0:
        return None
    shortfalls = np.asarray([(record.get("subsidy_amount") or 0) - (record.get("amount_released") or 0) for record in backlog], dtype=float)
    member_counts = np.asarray([record.get("members") or 0 for record in backlog], dtype=float)
    total_shortfall = float(shortfalls.sum())
    covers_all = total_shortfall <= budget
    funded_fraction = np.ones(len(backlog))
    if not covers_all:
        campuses = sorted({record["campus"] for record in backlog})
        budget_row = shortfalls
        floor_rows, floor_limits = [], []
        for campus in campuses:
            in_campus = np.asarray([1.0 if record["campus"] == campus else 0.0 for record in backlog])
            campus_shortfall = float((shortfalls * in_campus).sum())
            floor = FAIRNESS_FLOOR * min(campus_shortfall, budget * campus_shortfall / total_shortfall)
            floor_rows.append(-(shortfalls * in_campus))
            floor_limits.append(-floor)
        result = linprog(c=-member_counts, A_ub=np.vstack([budget_row, *floor_rows]), b_ub=np.asarray([budget, *floor_limits]),
                         bounds=(0, 1), method="highs")
        if not result.success:
            return None
        funded_fraction = result.x
    settled = funded_fraction >= 0.999
    per_campus = defaultdict(lambda: {"bookings": 0, "members": 0, "amount": 0.0})
    for record, fraction, shortfall, members_on_trip in zip(backlog, funded_fraction, shortfalls, member_counts):
        if fraction >= 0.999:
            per_campus[record["campus"]]["bookings"] += 1
            per_campus[record["campus"]]["members"] += int(members_on_trip)
        per_campus[record["campus"]]["amount"] += float(fraction * shortfall)
    return {"budget": float(budget), "budget_source": budget_source, "backlog_bookings": len(backlog), "backlog_amount": total_shortfall,
            "settled_bookings": int(settled.sum()), "settled_members": int(member_counts[settled].sum()), "covers_all": covers_all,
            "campuses": sorted(({"campus": campus, **totals} for campus, totals in per_campus.items()), key=lambda row: -row["amount"])}


# ---------------------------------------------------------------- 5. data quality

def _record_problems(records, tier_amounts):
    """{problem: number of records} from rule checks. Written as plain rules so they can move to Pandera or Great Expectations."""
    problems = Counter()
    seen = Counter()
    for record in records:
        ride_day = _parse(record)
        leader = (record.get("leader_name") or "").strip().lower()
        if leader and ride_day:
            seen[(leader, ride_day, record.get("service_day"), record.get("service_time"), record.get("campus"), record.get("plate_num"))] += 1
        subsidy, released = record.get("subsidy_amount") or 0, record.get("amount_released") or 0
        if subsidy > 0 and tier_amounts and subsidy not in tier_amounts:
            problems["unknown_tier"] += 1
        if subsidy > 0 and (record.get("members") or 0) == 0:
            problems["paid_without_members"] += 1
    problems["duplicate_booking"] = sum(count - 1 for count in seen.values() if count > 1)
    return +problems


def _record_features(record):
    subsidy, released, members = record.get("subsidy_amount") or 0, record.get("amount_released") or 0, record.get("members") or 0
    arrived = record.get("arrived_at") or ""
    hour = int(arrived[11:13]) if len(arrived) >= 13 and arrived[11:13].isdigit() else 12
    return [subsidy, members, subsidy / members if members else 0, released / subsidy if subsidy else 0, hour]


def quality_review(history_records, today):
    """Data-quality findings over the last QUALITY_WEEKS. (problem counts, outlier count, drift or None, note)"""
    import numpy as np
    from sklearn.ensemble import IsolationForest

    window_start = _week_start(today) - timedelta(weeks=QUALITY_WINDOW_WEEKS)
    dated = [record for record in history_records if _parse(record)]
    in_window = [record for record in dated if _parse(record) >= window_start]
    paid_history = [record for record in dated if (record.get("subsidy_amount") or 0) > 0]
    tier_counts = Counter(record["subsidy_amount"] for record in paid_history)
    tier_amounts = {amount for amount, count in tier_counts.items() if count >= max(3, 0.01 * len(paid_history))} if len(paid_history) >= 30 else set()
    problems = _record_problems(in_window, tier_amounts)
    outliers, drift = 0, None
    if len(paid_history) >= MIN_QUALITY_ROWS:
        forest = IsolationForest(n_estimators=200, random_state=0, contamination="auto").fit([_record_features(record) for record in paid_history])
        recent_paid = [record for record in in_window if (record.get("subsidy_amount") or 0) > 0]
        if recent_paid:
            scores = forest.decision_function([_record_features(record) for record in recent_paid])
            outliers = int(sum(1 for score in scores if score < -0.05))
        drift = _subsidy_drift(paid_history, today)
    note = None if len(paid_history) >= MIN_QUALITY_ROWS else "Outlier and drift checks skipped: not enough paid history yet."
    return problems, outliers, drift, note


def _subsidy_drift(paid_history, today):
    """Has subsidy per member shifted between the recent weeks and the weeks before them? None if not."""
    from scipy.stats import ks_2samp

    recent_start = _week_start(today) - timedelta(weeks=DRIFT_RECENT_WEEKS)
    baseline_start = recent_start - timedelta(weeks=DRIFT_BASELINE_WEEKS)
    per_member = lambda record: record["subsidy_amount"] / record["members"]
    usable = [record for record in paid_history if (record.get("members") or 0) > 0]
    recent = [per_member(record) for record in usable if _parse(record) >= recent_start]
    baseline = [per_member(record) for record in usable if baseline_start <= _parse(record) < recent_start]
    if len(recent) < MIN_DRIFT_ROWS or len(baseline) < MIN_DRIFT_ROWS:
        return None
    effect, p_value = ks_2samp(recent, baseline)
    if effect < MIN_DRIFT_EFFECT or p_value > 0.01:
        return None
    return {"recent_median": float(sorted(recent)[len(recent) // 2]), "baseline_median": float(sorted(baseline)[len(baseline) // 2])}


# ---------------------------------------------------------------- cards

# (singular, plural). Released amounts above the subsidy are not a problem: manual and rental amounts are released on top.
PROBLEM_WORDS = {
    "duplicate_booking": ("duplicate booking", "duplicate bookings"),
    "unknown_tier": ("subsidy amount outside the usual tiers", "subsidy amounts outside the usual tiers"),
    "paid_without_members": ("subsidy with no members", "subsidies with no members"),
}


def extra_insights(history_records, today, last_full_week, subsidy_budget=None):
    """(cards, notes, demand forecasts by campus). A model that fails is reported in the notes and never breaks the others."""
    cards, notes, demand = [], [], {}

    def run_model_step(label, step):
        try:
            return step()
        except Exception:  # noqa: BLE001 - one model failing must not take the whole overview down
            logger.exception("Recommendation model %r failed", label)
            notes.append(f"{label} is unavailable right now.")
            return None

    demand = run_model_step("Demand forecast", lambda: demand_forecasts(history_records, last_full_week)) or {}
    members = member_weeks(history_records, last_full_week)
    ordered_weeks = _all_weeks(history_records, last_full_week)

    outlook = run_model_step("Attendance model", lambda: attendance_outlook(members, ordered_weeks))
    if outlook:
        summary, note = outlook
        notes.extend([note] if note else [])
        for row in [summary_row for summary_row in summary if round(summary_row["expected_misses"]) >= 1 or summary_row["to_remind"]][:2]:
            misses = round(row["expected_misses"])
            overbook = min(50, round(100 * misses / max(1, row["rode_last_week"] - misses)))
            cards.append({
                "id": f"noshow-{row['campus']}", "kind": "noshow", "severity": "medium" if misses / row["rode_last_week"] >= 0.3 else "info",
                "title": f"{row['campus']}: about {misses} of {row['rode_last_week']} regular riders may miss next week",
                "detail": f"From each member's ride history ({row['model']}, score {row['score']:.2f}). {row['to_remind']} have a 50% or higher chance of missing: "
                          f"send them a reminder first. Overbooking by about {overbook}% would cover the likely gap.",
                "action": {"label": "Open leader attendance", "view": "leaders", "filter": {"campus": row["campus"]}},
            })

    membership = run_model_step("Membership groups", lambda: membership_outlook(members, ordered_weeks))
    if membership:
        summary, note = membership
        notes.extend([note] if note else [])
        for row in [summary_row for summary_row in summary if summary_row["at_risk"] + summary_row["lapsing"] >= 3][:2]:
            drifting = row["at_risk"]
            cards.append({
                "id": f"membership-{row['campus']}", "kind": "membership", "severity": "medium" if drifting + row["lapsing"] >= 10 else "info",
                "title": (f"{row['campus']}: {drifting} regular members are drifting away" if drifting
                          else f"{row['campus']}: {row['lapsing']} members have gone quiet"),
                "detail": f"{row['active']} active, {row['seasonal']} seasonal and {row['lapsing']} lapsing among {row['members']} repeat riders "
                          f"(grouped by ride history). Pastoral outreach could start with the {drifting or row['lapsing']}. Ridership is the only signal here.",
                "action": {"label": "Open leader attendance", "view": "leaders", "filter": {"campus": row["campus"]}},
            })

    allocation = run_model_step("Subsidy allocation", lambda: subsidy_allocation(history_records, last_full_week, subsidy_budget))
    if allocation:
        campus_text = "; ".join(f"{campus_row['campus']}: {campus_row['bookings']} bookings, {_peso(campus_row['amount'])}" for campus_row in allocation["campuses"][:3])
        title = (f"{_peso(allocation['budget'])} covers all {allocation['backlog_bookings']} unpaid bookings" if allocation["covers_all"]
                 else f"{_peso(allocation['budget'])} can settle {allocation['settled_bookings']} of {allocation['backlog_bookings']} unpaid bookings in full")
        cards.append({
            "id": "allocation", "kind": "allocation", "severity": "info" if allocation["covers_all"] else "medium", "title": title,
            "detail": f"Unpaid backlog is {_peso(allocation['backlog_amount'])}. Chosen to help the most members within the budget "
                      f"({allocation['settled_members']} members in fully settled bookings), with each campus guaranteed at least half its proportional share. "
                      f"{campus_text}. Budget: {allocation['budget_source']}.",
            "action": {"label": "See these unpaid bookings", "view": "records", "filter": {"flag": "short"},
                       "range": {"d0": (last_full_week - timedelta(weeks=SUBSIDY_BACKLOG_WEEKS - 1)).isoformat(), "d1": (last_full_week + timedelta(days=6)).isoformat()}},
        })

    quality_range = {"d0": (_week_start(today) - timedelta(weeks=QUALITY_WINDOW_WEEKS)).isoformat(), "d1": today.isoformat()}
    quality = run_model_step("Data quality checks", lambda: quality_review(history_records, today))
    if quality:
        problems, outliers, drift, note = quality
        notes.extend([note] if note else [])
        if problems:
            listed = ", ".join(f"{count} {PROBLEM_WORDS[name][0 if count == 1 else 1]}" for name, count in problems.most_common())
            cards.append({
                "id": "quality-integrity", "kind": "quality",
                "severity": "high" if problems.get("duplicate_booking") else "medium",
                "title": f"{sum(problems.values())} record problem{'s' if sum(problems.values()) != 1 else ''} to fix before approving funds",
                "detail": f"In the last {QUALITY_WINDOW_WEEKS} weeks: {listed}.",
                "action": {"label": "Review the last 8 weeks' records", "view": "records", "range": quality_range},
            })
        if outliers or drift:
            parts = []
            if outliers:
                parts.append(f"{outliers} recent subsidy request{'s' if outliers != 1 else ''} look unusual against past bookings")
            if drift:
                parts.append(f"subsidy per member has shifted (median {_peso(drift['recent_median'])} against {_peso(drift['baseline_median'])} before)")
            cards.append({
                "id": "quality-anomaly", "kind": "quality", "severity": "medium",
                "title": "Unusual subsidy pattern before approval", "detail": "; ".join(parts).capitalize() + ". Check them before funds go out.",
                "action": {"label": "Review the last 8 weeks' records", "view": "records", "range": quality_range},
            })
    return cards, notes, demand
