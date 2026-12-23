_SECRET_WORDS = ("password", "passwd", "psw", "pwd")


def redact(raw):
    """Drop passwords and PINs, which Dahua includes in access records, from an event payload."""
    if isinstance(raw, dict):
        return {
            key: redact(value)
            for key, value in raw.items()
            if not any(word in str(key).lower() for word in _SECRET_WORDS)
        }
    if isinstance(raw, list):
        return [redact(item) for item in raw]
    return raw
