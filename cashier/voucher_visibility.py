"""Who is shown a voucher code. Verifying means typing the code the Leader presents, so a verifier must not read it here first."""

HIDDEN_VOUCHER_TEXT = 'Hidden until verified'
NO_VOUCHER_VALUES = (None, '', 'N/A')


def visible_voucher_code(voucher_code, is_verified, viewer_may_verify):
    """The code as this viewer may see it. A placeholder, not a blank, so the trip still counts as having a voucher."""
    if voucher_code in NO_VOUCHER_VALUES or is_verified or not viewer_may_verify:
        return voucher_code
    return HIDDEN_VOUCHER_TEXT
