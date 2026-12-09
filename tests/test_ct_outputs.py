"""표시 바이트 주변이 맞게 나오는지, 화면에 이름이 새지 않는지 본다."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import ct_outputs  # noqa: E402
from test_ct_tests import s  # noqa: E402

SIG = b'\xff\xeb\x03\x06\xfa\xff\xec\x03'


def item(name, flag):
    return s(name) + b'\x00\x10\x00' + SIG + bytes([flag]) + b'\x07\x07'


class CtOutputsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.data = b'\x00\x01\x05a.b.c@' + b''.join(
            item('secret_var_%d' % n, 2 if n % 3 else 0) for n in range(9))
        self.path = os.path.join(self.tmp.name, 'secret_file')
        with open(self.path, 'wb') as f:
            f.write(self.data)

    def screen(self, *args):
        lines = ct_outputs.run(list(args))
        text = '\n'.join(lines)
        self.assertNotIn('secret', text.lower())
        self.assertLessEqual(len(lines), 40)
        self.assertTrue(all(len(ln) <= 120 for ln in lines))
        return text

    def test_look(self):
        first = self.data.find(SIG) + len(SIG)
        second = self.data.find(SIG, first) + len(SIG)
        text = self.screen('look', self.path, str(first), str(second))
        self.assertIn('@%d 값 00. ' % first, text)
        self.assertIn('@%d 값 02. ' % second, text)
        self.assertIn('8바이트 9곳', text)
        self.assertIn('앞 1번째 문자열(11바이트 앞에서 끝남): fc(12)"a{6}_a{3}_9"', text)
        self.assertIn('그 자리의 값: 02 6곳, 00 3곳', text)
        self.assertIn('거리: 11바이트 9곳', text)
        self.assertIn('문자열 수: 1개 8곳', text)
        self.assertIn('서로 다른 것: 9가지', text)

    def test_bad_input(self):
        self.assertIn('바이트 하나로 읽히지 않는다', self.screen('look', self.path, '12'))
        self.assertIn('오류: 종류=', self.screen('look', self.path + '_secret_no', '5'))
        self.assertIn('오류: 종류=', self.screen('look', self.path, 'secret'))
        self.assertIn('사용:', self.screen('look'))


if __name__ == '__main__':
    unittest.main()
