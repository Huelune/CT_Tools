"""기록의 모양을 맞게 묶는지, 화면에 글자가 새지 않는지 본다."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import ct_shape  # noqa: E402
from test_ct_classes import name, ref  # noqa: E402
from test_fst import s  # noqa: E402

PKG = 'com.codescroll.ut.model.'


class CtShapeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(self.tmp.name)
        self.path = os.path.join(self.tmp.name, 'secret_file')
        # 1000 UtTest, 1001 UtVar, 1002 Flag(enum). 변수 5개: 처음 것은 이름이 적힌 곳, 마지막 것은 모양이 다르다.
        head = b'\x00' + name(PKG + 'UtTest')
        first_string = len(head)
        var = b'\x00' + ref(1) + b'\xfa' + ref(2)
        self.write(head + s('secret_test') + b'\x05'
                   + b'\x00' + name(PKG + 'UtVar') + b'\xfa' + name(PKG + 'Flag') + b'\x01' + s('secret.v0') + b'\x00'
                   + b''.join(var + b'\x02' + s('secret.v%d' % n) + b'\x00' for n in (1, 2, 3))
                   + var + b'\x00' + bytes([0xf9, first_string]) + b'secretraw' + b'\xf9\x7f')

    def write(self, data):
        with open(self.path, 'wb') as f:
            f.write(data)

    def screen(self, *args):
        lines = ct_shape.run(self.path, *args)
        text = '\n'.join(lines)
        self.assertNotIn('secret', text.lower())
        self.assertLessEqual(len(lines), 40)
        self.assertTrue(all(len(ln) <= 120 for ln in lines))
        return text

    def test_shapes(self):
        text = self.screen()
        self.assertIn('문자열 5, 객체 6, 배열 0, 참조 1 (가리키는 곳을 못 찾은 f9 1곳), enum 5', text)
        self.assertIn('머리(첫 UtVar 앞 47바이트): {UtTest S 05', text)
        self.assertIn('UtVar 객체 5개, 모양 3가지', text)
        self.assertIn('x3 21: {UtVar Flag:2 S 00', text)
        self.assertIn('{UtVar Flag:1 S 00', text)
        self.assertIn('{UtVar Flag:0 @S T(9) f9 7f', text)
        self.assertLess(text.index('x3 '), text.index('Flag:1'))      # 많은 모양이 먼저
        with open(ct_shape.FULL_NAME, encoding='utf-8') as f:
            full = f.read()
        self.assertIn('S"secret.v0"', full)
        self.assertIn('T"secretraw"', full)

    def test_other_class_and_many_shapes(self):
        self.assertIn('UtTest 객체 1개, 모양 1가지', self.screen('1000'))
        self.assertIn('객체로 나오지 않는다', self.screen('1002'))
        # 모양이 모두 다르고 긴 기록 60개: 한 화면을 넘지 않고 남은 수를 알려 준다.
        self.write(b'\x00' + name(PKG + 'UtVar') + b''.join(
            b'\x00' + ref(0) + bytes([n]) + b'\x01\x02\x03' * 150 for n in range(1, 60)))
        self.assertRegex(self.screen(), r'\.\.\. 모양 \d+가지 생략')

    def test_bad_input(self):
        self.assertIn('오류: 종류=', self.screen('secret'))
        self.write(b'\x00' + name(PKG + 'Kind'))
        self.screen()
        self.write(b'secret text')
        self.assertIn('CT 테스트 파일이 아니다', self.screen())
        self.path += '_secret_no'
        self.assertIn('오류: 종류=', self.screen())


if __name__ == '__main__':
    unittest.main()
