MAX_COLS = 48
MAX_ROWS = 256
MAX_ACTIVE = 20
MAX_ISSUED = 65536


class Bad(ValueError):
    pass


def integer(value, lo, hi):
    if type(value) is not int or not lo <= value <= hi:
        raise Bad('bad_integer')
    return value


def identifier(value):
    if not isinstance(value, str) or not 1 <= len(value) <= 40 or not value.isascii() or not value.isprintable():
        raise Bad('bad_name')
    return value


def array(value, lo, hi):
    if not isinstance(value, list) or not lo <= len(value) <= hi:
        raise Bad('bad_array')
    return value


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise Bad('duplicate_key')
        result[key] = value
    return result
