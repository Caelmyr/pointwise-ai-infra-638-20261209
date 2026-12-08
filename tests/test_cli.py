import io
import json
import unittest
from rebase_slate.__main__ import run


class TestEntry(unittest.TestCase):
    def replay(self,*requests):
        wire = io.BytesIO(b'\n'.join(json.dumps(req).encode() if isinstance(req,dict) else req for req in requests))
        out = io.StringIO()
        self.assertEqual(run(wire,out),0)
        return [json.loads(line) for line in out.getvalue().splitlines()]

    def start(self):
        return {'op':'start','label':'audit','width':1,'limit_q':2,'rows':[['r',[1]]]}

    def test_bad_json_continues(self):
        # TRAP-31
        out = self.replay(b'{"op":"pred',self.start(),{'op':'predict'})
        self.assertEqual([row['event'] for row in out],['error','start','predict'])
        self.assertEqual(out[-1]['scores_q'],[['r',0]])

    def test_reopen_label(self):
        out = self.replay(self.start(),{'op':'end'},self.start(),{'op':'end'})
        self.assertEqual(out[1],out[3])

    def test_ndjson_extra_keys_fail(self):
        out = self.replay(self.start(),{'op':'predict','worker':'w'})
        self.assertEqual(out[-1]['code'],'bad_operation')

    def test_foreign_worker_and_invalid_request_do_not_spend_a_valid_ticket(self):
        requests = [
            {'op':'start','label':'a','width':1,'limit_q':1<<20,'rows':[['r',[1]]]},
            {'op':'offer','ticket':'t','worker':'owner','blocks':[[0,[[0,1]]]]},
            {'op':'take','ticket':'t','worker':'foreign'},
            b'{"op":"take","ticket":"t","worker":"owner","worker":"owner"}',
            {'op':'take','ticket':'t','worker':'owner'},
            {'op':'take','ticket':'t','worker':'owner'},
            {'op':'end'},
        ]
        responses = self.replay(*requests)
        self.assertEqual(responses[2]['code'],'no_ticket')
        self.assertEqual(responses[3]['code'],'bad_json')
        self.assertEqual(responses[4]['weights_q'],[1<<20])
        self.assertEqual(responses[5]['code'],'already_taken')
        self.assertEqual(responses[-1]['taken'],1)

    def test_invalid_open_keeps_existing_open_campaign(self):
        duplicate = {**self.start(), 'label': 'elsewhere'}
        output = self.replay(self.start(),duplicate,{'op':'predict'},{'op':'end'})
        self.assertEqual(output[1],{'event':'error','op':'start','code':'already_open'})
        self.assertEqual(output[2],{'event':'predict','revision':0,'blocked':False,'scores_q':[['r',0]]})
        self.assertEqual(output[3]['label'],'audit')

    def test_adjacent_lines_can_include_crlf_and_last_line_without_newline(self):
        requests = self.replay(json.dumps(self.start()).encode()+b'\r',b'{"op":"predict"}\r',b'{"op":"end"}')
        self.assertEqual([reply['event'] for reply in requests],['start','predict','end'])

    def test_malformed_utf8_can_be_followed_by_valid_end(self):
        replies = self.replay(self.start(),b'{"op":"take","ticket":"\xff","worker":"w"}',{'op':'end'})
        self.assertEqual(replies[1]['code'],'bad_json')
        self.assertEqual(replies[2]['revision'],0)
        self.assertEqual(replies[2]['active'],0)
