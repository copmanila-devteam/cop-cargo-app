"""
Calendar weeks for the Approval history page and its Excel export.

A week runs Monday to Sunday and is numbered like the calendar weeks (CW) in Operations Intelligence: ISO 8601,
where week 1 is the week that holds the first Thursday of the year. Some years have 53 weeks.
Until release 1.24.6 the export counted Wednesday-to-Tuesday weeks from 1 January, which never matched the CW shown elsewhere.
"""
from datetime import date, timedelta

MONDAY = 1
DAYS_FROM_MONDAY_TO_SUNDAY = 6
# 28 December always falls in the last calendar week of its year
LAST_WEEK_ANCHOR = (12, 28)


def today_in_portal_time():
    from django.utils import timezone
    return timezone.localdate()


def calendar_year_and_week(day=None):
    """(calendar-week year, week number) of a day. Early January can still belong to the last week of the year before."""
    iso_year, iso_week, _weekday = (day or today_in_portal_time()).isocalendar()
    return iso_year, iso_week


def weeks_in_calendar_year(year):
    return date(year, *LAST_WEEK_ANCHOR).isocalendar()[1]


def week_name(week_number):
    """The value the page and the export form send, for example 'Week 51'."""
    return f"Week {week_number}"


def week_number_from_name(name):
    return int(str(name).split(' ')[1])


def export_period_title(start_date, end_date):
    """The period part of an export's file name: '2026 - CW50', with the dates added when it is not exactly one week."""
    year, first_week = calendar_year_and_week(start_date)
    last_week = calendar_year_and_week(end_date)[1]
    weeks = f'CW{first_week}' if first_week == last_week else f'CW{first_week}-CW{last_week}'
    is_one_full_week = start_date.weekday() == MONDAY - 1 and (end_date - start_date).days == DAYS_FROM_MONDAY_TO_SUNDAY
    return f'{year} - {weeks}' if is_one_full_week else f'{year} - {weeks} ({start_date} to {end_date})'


def calendar_week_range(week_number, day=None):
    """Monday and Sunday of that calendar week, in the calendar-week year of `day` (today when left out)."""
    year, _current_week = calendar_year_and_week(day)
    monday = date.fromisocalendar(year, week_number, MONDAY)
    return monday, monday + timedelta(days=DAYS_FROM_MONDAY_TO_SUNDAY)


def week_label(week_number, day=None):
    """'Week 51 · Dec 14 to Dec 20'."""
    monday, sunday = calendar_week_range(week_number, day)
    return f"{week_name(week_number)} · {monday.strftime('%b %d').replace(' 0', ' ')} to {sunday.strftime('%b %d').replace(' 0', ' ')}"


def calendar_week_choices(day=None):
    """Every week of the current calendar-week year as (value, label) pairs for a dropdown."""
    year, _current_week = calendar_year_and_week(day)
    return [(week_name(number), week_label(number, day)) for number in range(1, weeks_in_calendar_year(year) + 1)]


def current_week_name(day=None):
    return week_name(calendar_year_and_week(day)[1])
