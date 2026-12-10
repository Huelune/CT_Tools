"""클래스 표의 번호와 횟수가 맞는지, 화면에 이름이 새지 않는지 본다."""
import csv
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import ct_classes  # noqa: E402
from test_fst import s, width  # noqa: E402


def name(text, mode=1):
    return bytes([mode, len(text)]) + text.encode('ascii')


def ref(n):
    return b'\xff' + (1000 + n).to_bytes(2, 'little')


class CtClassesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(self.tmp.name)
        self.path = os.path.join(self.tmp.name, 'secret_file')

    def write(self, data):
        with open(self.path, 'wb') as f:
            f.write(data)

    def screen(self, *args):
        lines = ct_classes.run(self.path, *args)
        text = '\n'.join(lines)
        self.assertNotIn('secret', text.lower())
        self.assertLessEqual(len(lines), 40)
        self.assertTrue(all(width(ln) <= 120 for ln in lines), max(lines, key=width))
        return text

    def test_table(self):
        # 1000 뿌리, 1001 회사 클래스, 1002 enum, 1003 배열. 문자열 안의 클래스 이름은 세지 않는다.
        self.write(b'\x00' + name('com.codescroll.ut.model.Root') + s('secret.name') + s('com.codescroll.ut.NotAClass')
                   + b'\x00' + name('com.secretcorp.Thing', mode=0) + b'\x07'
                   + b'\xfa' + name('com.codescroll.ut.model.Kind') + b'\x02'
                   + b'\xfb' + name('[Lcom.codescroll.ut.model.Item;') + b'\x03'
                   + (b'\x00' + ref(1) + b'\x06\xfa' + ref(2) + b'\x00') * 3
                   + b'\xfa' + ref(2) + b'\x02' + b'\x11' + ref(3) + b'\x00' + ref(7))
        text = self.screen()
        self.assertIn('클래스 4개', text)
        self.assertIn("'~' = com.codescroll.ut.model", text)
        self.assertIn('1000      1      0      0      0  ~.Root', text)
        self.assertIn('1001      4      0      0      0  a{3}.a{10}.Aa{4}', text)
        self.assertIn('1002      0      5      0      0  ~.Kind [0번 3, 2번 2]', text)
        self.assertIn('1003      0      0      1      1  ~.Item[]', text)
        self.assertIn('표 밖의 번호를 가리키는 곳: 1곳', text)
        with open(ct_classes.CSV_NAME, encoding='utf-8-sig', newline='') as f:
            rows = list(csv.reader(f))
        self.assertEqual(rows[2][:3], ['1001', 'com.secretcorp.Thing', '4'])

    def test_pages(self):
        self.write(b''.join(b'\x00' + name('com.codescroll.ut.C%d' % n) for n in range(50)))
        text = self.screen()
        self.assertIn('클래스 50개', text)
        self.assertIn('16개 더 있다', text)
        self.assertIn('시작 번호 1034', text)
        text = self.screen('1034')
        self.assertIn('1049 ', text)
        self.assertNotIn('1033 ', text)
        self.assertNotIn('더 있다', text)

    def test_bad_input(self):
        self.write(b'secret text')
        self.assertIn('CT 테스트 파일이 아니다', self.screen())
        self.write(b'\x00' + name('com.codescroll.ut.Root'))
        self.assertIn('오류: 종류=', self.screen('secret'))
        self.path += '_secret_no'
        self.assertIn('오류: 종류=', self.screen())


if __name__ == '__main__':
    unittest.main()
