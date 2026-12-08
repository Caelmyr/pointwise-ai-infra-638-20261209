"""The request shape shared by the gateway and its terminal clients."""
import json
from .contract import Bad, unique


FIELDS = {
    'start': ('label', 'width', 'limit_q', 'rows'),
    'offer': ('ticket', 'worker', 'blocks'),
    'take': ('ticket', 'worker'),
    'refresh': ('rows',),
    'predict': (),
    'end': (),
}


def encode(obj):
    return json.dumps(obj, ensure_ascii=True, separators=(',', ':'), allow_nan=False)


def invalid_constant(value):
    raise Bad('bad_json')


def read_object(line):
    if line is None:
        raise Bad('line_too_large')
    try:
        body = line.decode('utf-8') if isinstance(line, bytes) else line
        obj = json.loads(body, object_pairs_hook=unique, parse_constant=invalid_constant)
    except (ValueError, UnicodeError, RecursionError):
        raise Bad('bad_json') from None
    if not isinstance(obj, dict):
        raise Bad('bad_operation')
    return obj


def read_request(line):
    obj = read_object(line)
    action = obj.get('op')
    if not isinstance(action, str):
        raise Bad('bad_operation')
    fields = FIELDS.get(action)
    if fields is None or set(obj) != {'op', *fields}:
        raise Bad('bad_operation')
    return action, [obj[key] for key in fields]


def read_receipt(line):
    obj = read_object(line)
    event = obj.get('event')
    if not isinstance(event, str) or event not in (*FIELDS, 'error'):
        raise Bad('bad_receipt')
    if event == 'error' and not isinstance(obj.get('code'), str):
        raise Bad('bad_receipt')
    return obj


def error_receipt(action, error):
    return {'event': 'error', 'op': action, 'code': str(error)}
