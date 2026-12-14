"""Text helpers that turn raw values into markdown-safe table cells."""

ELLIPSIS = "..."
TRUE_WORD = "yes"
FALSE_WORD = "no"


def escape_cell(text: str) -> str:
    """Escapes characters that would break a markdown table cell.

    Pipes are backslash-escaped and newlines become ``<br>`` so a single
    value never spills into a neighbouring column or row.

    Args:
        text: The raw cell text.

    Returns:
        The escaped text.
    """
    cleaned = text.replace("\r\n", "\n").replace("|", "\\|")
    return cleaned.replace("\n", "<br>")


def truncate(text: str, limit: int) -> str:
    """Shortens *text* to at most *limit* characters, ending in an ellipsis.

    Args:
        text: The text to shorten.
        limit: Maximum length of the result; must be at least 4.

    Returns:
        The original text if it fits, otherwise a shortened copy.

    Raises:
        ValueError: If *limit* is too small to hold the ellipsis.
    """
    if limit <= len(ELLIPSIS):
        raise ValueError("limit must leave room for the ellipsis")
    if len(text) <= limit:
        return text
    return text[: limit - len(ELLIPSIS)].rstrip() + ELLIPSIS


def format_number(
    value: int | float, decimals: int = 2, grouping: bool = True
) -> str:
    """Formats an int or float for display in a numeric column.

    Args:
        value: The number to format.
        decimals: Digits after the decimal point for floats.
        grouping: Whether to insert thousands separators.

    Returns:
        The formatted number.
    """
    sep = "," if grouping else ""
    if isinstance(value, int) and not isinstance(value, bool):
        return f"{value:{sep}d}"
    return f"{value:{sep}.{decimals}f}"


def format_flag(value: object) -> str:
    """Renders a boolean as a short word.

    Args:
        value: The boolean to render.

    Returns:
        "yes" for truthy values and "no" otherwise.
    """
    return TRUE_WORD if value else FALSE_WORD


def display_width(text: str) -> int:
    """Returns the width a cell occupies, ignoring ``<br>`` line breaks.

    Args:
        text: Escaped cell text.

    Returns:
        The length of the longest line in the cell.
    """
    return max(len(part) for part in text.split("<br>"))
