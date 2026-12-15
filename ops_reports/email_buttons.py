"""Call-to-action buttons for CarGO emails.

Emails never show raw links. Each button goes through the login page first (/login/?next=...),
so a forwarded email cannot open a reports page without signing in.
"""
from html import escape
from urllib.parse import quote, urlencode

BUTTON_COLOR = "#0a7d5a"  # CarGo brand green (--accent in the portal)


def login_first_url(base_url, reports_path, filters=None):
    """https://site/login/?next=/reports/approvals/%3Fcampus%3DMain"""
    target_path = reports_path + (f"?{urlencode(filters)}" if filters else "")
    return f"{base_url.rstrip('/')}/login/?next={quote(target_path, safe='/')}"


def button_html(label, url):
    """A table-based button: the only button shape Outlook draws reliably."""
    return (
        '<table role="presentation" cellpadding="0" cellspacing="0" style="display:inline-table;margin:4px 8px 4px 0">'
        f'<tr><td style="background:{BUTTON_COLOR};border-radius:6px">'
        f'<a href="{escape(url, quote=True)}" style="display:inline-block;padding:9px 18px;font-family:Inter,Aptos,Calibri,Arial,sans-serif;'
        f'font-size:11pt;font-weight:bold;color:#ffffff;text-decoration:none">{escape(label)}</a>'
        '</td></tr></table>'
    )
