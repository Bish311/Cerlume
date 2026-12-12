NUL_CHARACTER = "\x00"
NUL_MESSAGE = "value must not contain NUL characters"


def reject_nul[T: str | None](value: T) -> T:
    if value is not None and NUL_CHARACTER in value:
        raise ValueError(NUL_MESSAGE)
    return value
