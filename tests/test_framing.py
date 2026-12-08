import io
import json
import unittest
from rebase_slate.__main__ import run
from rebase_slate.stream.contract import Bad
from rebase_slate.stream.lines import MAX_RECORD, lines
from rebase_slate.stream.messages import encode, read_receipt, read_request


class TestBoundedCapture(unittest.TestCase):
    def test_exact_limit_with_separator(self):
        wire = io.BytesIO(b'1234\n567\n')
        entries = list(lines(wire,4))
        self.assertEqual([row.number for row in entries],[1,2])
        self.assertEqual([row.body for row in entries],[b'1234',b'567\n'])

    def test_large_capture_drained_before_next_object(self):
        # TRAP-34
        payload = b'x' * (MAX_RECORD + 19) + b'\n'
        payload += b'{"op":"start","label":"safe","width":1,"limit_q":0,"rows":[["p",[0]]]}\n'
        payload += b'{"op":"predict"}\n'
        output = io.StringIO()
        self.assertEqual(run(io.BytesIO(payload),output),0)
        rows = list(map(json.loads,output.getvalue().splitlines()))
        self.assertEqual(rows[0],{'event':'error','op':None,'code':'line_too_large'})
        self.assertEqual(rows[1],{'event':'start','label':'safe','revision':0})
        self.assertEqual(rows[2]['scores_q'],[['p',0]])

    def test_line_at_eof_without_newline(self):
        wire = io.BytesIO(b'abcdef')
        entries = list(lines(wire,6))
        self.assertEqual(len(entries),1)
        self.assertEqual(entries[0].body,b'abcdef')

    def test_oversize_without_newline_has_one_error_line(self):
        wire = io.BytesIO(b'abcdefg')
        entries = list(lines(wire,3))
        self.assertEqual(len(entries),1)
        self.assertIsNone(entries[0].body)

    def test_whitespace_line_is_still_a_request(self):
        wire = io.BytesIO(b' \t\n{"op":"end"}\n')
        output = io.StringIO()
        run(wire,output)
        self.assertEqual(list(map(json.loads,output.getvalue().splitlines())),[
            {'event':'error','op':None,'code':'bad_json'},
            {'event':'error','op':'end','code':'no_campaign'},
        ])


class TestReceiptWire(unittest.TestCase):
    def test_duplicate_nested_keys(self):
        raw = b'{"op":"offer","blocks":[{"a":1,"a":2}],"worker":"w","ticket":"t"}'
        with self.assertRaisesRegex(Bad,'bad_json'):
            read_request(raw)

    def test_utf8_required_even_if_json_can_auto_detect(self):
        raw = '{"op":"end"}'.encode('utf-16')
        with self.assertRaisesRegex(Bad,'bad_json'):
            read_request(raw)

    def test_nan_or_infinite_inputs_are_rejected(self):
        for token in ('NaN','Infinity','-Infinity'):
            with self.subTest(token=token):
                raw = '{"op":"start","limit_q":'+token+'}'
                with self.assertRaisesRegex(Bad,'bad_json'):
                    read_request(raw)

    def test_reordered_fields_bind_by_name(self):
        action, values = read_request(b'{"worker":"w","op":"take","ticket":"x"}\n')
        self.assertEqual(action,'take')
        self.assertEqual(values,['x','w'])

    def test_object_is_required(self):
        for raw in ('[]','1','null','"end"'):
            with self.subTest(raw=raw), self.assertRaisesRegex(Bad,'bad_operation'):
                read_request(raw)

    def test_invalid_receipts_rejected_by_operator_client(self):
        for row in ({'op':'start'},{'event':'bogus'},{'event':'error','code':23}):
            with self.subTest(row=row), self.assertRaisesRegex(Bad,'bad_receipt'):
                read_receipt(encode(row))

    def test_receipt_preserves_large_signed_integers(self):
        row = {'event':'predict','revision':3,'scores_q':[['late',-(1<<70)],['now',1<<75]]}
        self.assertEqual(read_receipt(encode(row)),row)
