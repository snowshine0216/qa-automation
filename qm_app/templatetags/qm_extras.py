from django import template
from datetime import datetime

register = template.Library()


@register.filter
def get_item(dictionary, key):
    """
    Get an item from a dictionary by key.

    Usage:
        {{ my_dict|get_item:key_var }}
    """
    if not dictionary:
        return None

    return dictionary.get(key)


@register.filter
def safe_date(value, format_string="M d, Y"):
    """
    Format a date safely, regardless of whether it's a string or datetime object.

    Usage:
        {{ value|safe_date:"M d, Y" }}
    """
    if not value:
        return ""

    try:
        # Special case for Unix timestamp format
        if format_string == 'U':
            if isinstance(value, str):
                # Try to parse the ISO formatted string
                dt = datetime.fromisoformat(value.replace('Z', '+00:00'))
                return str(int(dt.timestamp()))
            else:
                # Assume it's already a datetime
                return str(int(value.timestamp()))

        if isinstance(value, str):
            # Try to parse the ISO formatted string
            dt = datetime.fromisoformat(value.replace('Z', '+00:00'))
            return dt.strftime(format_string.replace('Y', '%Y').replace('M', '%b').replace('d', '%d'))
        else:
            # Assume it's already a datetime
            return value.strftime(format_string.replace('Y', '%Y').replace('M', '%b').replace('d', '%d'))
    except (ValueError, AttributeError, TypeError):
        # If it can't be parsed, return as is
        return f"{value}"


@register.filter
def safe_time(value, format_string="H:i"):
    """
    Format a time safely, regardless of whether it's a string or datetime object.

    Usage:
        {{ value|safe_time:"H:i" }}
    """
    if not value:
        return ""

    try:
        if isinstance(value, str):
            # Try to parse the ISO formatted string
            dt = datetime.fromisoformat(value.replace('Z', '+00:00'))
            return dt.strftime(format_string.replace('H', '%H').replace('i', '%M'))
        else:
            # Assume it's already a datetime
            return value.strftime(format_string.replace('H', '%H').replace('i', '%M'))
    except (ValueError, AttributeError, TypeError):
        # If it can't be parsed, return as is
        return f"{value}"


@register.filter
def username_from_email(email):
    """
    Extract username part from an email address.

    Usage:
        {{ user.email|username_from_email }}
    """
    if not email:
        return ""

    if '@' in email:
        return email.split('@')[0]
    else:
        return email
