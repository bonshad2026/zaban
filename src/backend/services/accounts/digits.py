_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")


def normalize_digits(text: str) -> str:
    # Persian and Arabic-Indic digits become ASCII, so a typed password, code or username
    # does not depend on the keyboard. Letters are left as they are, so case still matters.
    return text.translate(_DIGITS)
