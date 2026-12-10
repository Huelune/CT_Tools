"""달라진 곳이 맞게 나오는지, 화면에 이름이 글자로도 16진수로도 새지 않는지 본다."""
import os
import sys
import tempfile
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import ct_diff  # noqa: E402
from test_fst import s, width  # noqa: E402

HEX_SECRET = ' '.join('%02x' % c for c in b'secret')


class CtDiffTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(self.tmp.name)

    def write(self, name, data):
        p = os.path.join(self.tmp.name, name)
        with open(p, 'wb') as f:
            f.write(data)
        return p

    def screen(self, a, b):
        lines = ct_diff.run(a, b)
        text = '\n'.join(lines)
        self.assertNotIn('secret', text.lower())
        self.assertNotIn(HEX_SECRET, text)
        self.assertLessEqual(len(lines), 40)
        self.assertTrue(all(width(ln) <= 120 for ln in lines), max(lines, key=width))
        return text

    def test_removed_item_and_count(self):
        head = b'\x00\x01\x05a.b.c@'
        item = lambda name, flag: b'\xf7\x00' + s(name) + bytes([flag])
        a = head + b'\x03' + item('secret_one', 1) + item('secret_two', 1) + item('secret_xyz', 1) + b'\xff'
        b = head + b'\x02' + item('secret_one', 1) + item('secret_xyz', 0) + b'\xff'
        text = self.screen(self.write('secret_a', a), self.write('secret_b', b))
        self.assertIn('차이 -15', text)
        self.assertIn('전: 03', text)
        self.assertIn('후: 02', text)
        self.assertIn('전: S(12) 01', text)                           # 빠진 항목: 문자열은 바이트 수만 보인다

    def test_enum_and_value_change(self):
        name = lambda text: bytes([1, len(text)]) + text.encode('ascii')
        head = b'\x00' + name('com.codescroll.ut.model.UtVar') + b'\xfa' + name('com.codescroll.ut.model.InOutFlag')
        tail = s('secret.name') + b'\x00\x10\x01\x00\x1f'
        a = head + b'\x01' + tail + b'\x06secret'
        b = head + b'\x00' + tail + b'\x09secretval'
        text = self.screen(self.write('secret_a', a), self.write('secret_b', b))
        self.assertIn('달라진 곳 2군데', text)
        self.assertIn('전: InOutFlag:1', text)
        self.assertIn('후: InOutFlag:0', text)
        self.assertIn('InOutFlag:1 S(13) List(1)', text)
        self.assertIn('전: B(9)', text)
        self.assertIn('후: B(12)', text)

    def test_shifted_reference_is_not_a_difference(self):
        head = b'\x00\x01\x05a.b.c@'
        tail = lambda at: s('secret_one') + b'\x05' + bytes([0xf9, at]) + b'\x06'
        a = head + b'\x01' + tail(len(head) + 1)
        b = head + b'\x02\x03\x04' + tail(len(head) + 3)        # 앞이 2바이트 늘어 참조의 위치 값이 달라진다
        text = self.screen(self.write('secret_a', a), self.write('secret_b', b))
        self.assertIn('달라진 곳 1군데', text)
        self.assertIn('전: 01', text)
        self.assertIn('후: 02 03 04', text)

    def test_large_repetitive_file_is_fast(self):
        item = lambda n: b'\xf7\x00' + s('secret_%05d' % n) + b'\x00' * 40 + b'\x01'
        a = b'\x00\x01\x05a.b.c@' + b''.join(item(n) for n in range(4000))
        b = a.replace(item(1234), b'').replace(item(3000), item(3000)[:-1] + b'\x00')
        start = time.time()
        text = self.screen(self.write('secret_a', a), self.write('secret_b', b))
        self.assertLess(time.time() - start, 5)
        self.assertIn('달라진 곳 2군데', text)
        self.assertIn('전: 01', text)

    def test_many_regions_and_missing(self):
        a = bytes(range(0, 200, 2)) * 2
        b = bytes(x ^ (x % 7 == 0) for x in a)
        self.assertIn('그 밖에', self.screen(self.write('secret_a', a), self.write('secret_b', b)))
        self.assertIn('오류: 종류=', self.screen(self.write('secret_a', a), os.path.join(self.tmp.name, 'secret_no')))


if __name__ == '__main__':
    unittest.main()
