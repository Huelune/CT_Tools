"""자식 변수의 표시만 세고 끄는지, 원본을 건드리지 않는지, 화면에 이름이 새지 않는지 본다."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import ct_flag  # noqa: E402
from test_ct_classes import name, ref  # noqa: E402
from test_fst import s, width  # noqa: E402

PKG = 'com.codescroll.ut.model.'


class CtFlagTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(self.tmp.name)
        os.mkdir('secret_dir')
        self.path = os.path.join(self.tmp.name, 'secret_dir', 'secret_file')
        # 1000 UtTest, 1001 DetailKind, 1002 FunctionType, 1003 InOutFlag. 클래스 이름은 서로 떨어뜨려 먼저 적어 둔다.
        d = (b'\x00' + name(PKG + 'UtTest') + b'\xfa' + name(PKG + 'DetailKind') + b'\x0d\x77'
             + b'\xfa' + name(PKG + 'FunctionType') + b'\x06\x77' + b'\xfa' + name(PKG + 'InOutFlag') + b'\x00\x77')
        shared = len(d)
        d += s('secret.shared')
        parent = b'\xff\xfa' + ref(2) + b'\x06\xfa' + ref(3) + b'\x01\x00\x10\x01'          # DetailKind 없음: 자식 아님
        child = lambda flag, text: (b'\xfa' + ref(1) + b'\x0d\xfa' + ref(2) + b'\x06\xfa' + ref(3) + bytes([flag])
                                    + b'\x00\x10\x00\xff\x00\x10\x00\xff\xff\xff' + text + s('secret.other'))
        d += (parent + child(1, s('secret.in1')) + parent + child(1, b'\xf9\x80' + shared.to_bytes(2, 'little'))
              + parent + child(2, s('secret.out')) + parent + child(0, s('secret.off')))
        self.data = d
        with open(self.path, 'wb') as f:
            f.write(d)

    def screen(self, *args, path=None):
        lines = ct_flag.run(path or self.path, *args)
        text = '\n'.join(lines)
        self.assertNotIn('secret', text.lower())
        self.assertLessEqual(len(lines), 40)
        self.assertTrue(all(width(ln) <= 120 for ln in lines), max(lines, key=width))
        return text

    def test_count(self):
        self.assertIn('자식 변수 4개: input 2, output 1, 꺼짐 1, 알 수 없음 0', self.screen())
        with open(ct_flag.LIST_NAME, encoding='utf-8') as f:
            self.assertEqual(f.read().splitlines(), ['1\tinput\tsecret.in1', '2\tinput\tsecret.shared',
                                                     '3\toutput\tsecret.out', '4\t꺼짐\tsecret.off'])
        self.assertFalse(os.path.exists(ct_flag.OUT_DIR))

    def test_turn_off(self):
        text = self.screen('2', '3')
        self.assertIn('끈 것: input 1개, output 1개. 바꾼 것은 2바이트이고 길이는 같다.', text)
        with open(self.path, 'rb') as f:
            self.assertEqual(f.read(), self.data)                      # 원본은 그대로
        out = os.path.join(ct_flag.OUT_DIR, 'secret_file')
        with open(out, 'rb') as f:
            fixed = f.read()
        self.assertEqual(len(fixed), len(self.data))
        self.assertEqual([(a, b) for a, b in zip(self.data, fixed) if a != b], [(1, 0), (2, 0)])
        self.assertIn('자식 변수 4개: input 1, output 0, 꺼짐 3', self.screen(path=out))   # 부모의 표시는 그대로

    def test_refuses(self):
        for numbers in (('4',), ('1', '9'), ('0',)):
            self.assertIn('아무것도 하지 않았다', self.screen(*numbers))
        self.assertFalse(os.path.exists(ct_flag.OUT_DIR))
        self.assertIn('오류: 종류=', self.screen('secret'))
        self.assertIn('오류: 종류=', self.screen(path=self.path + '_secret_no'))
        with open(self.path, 'wb') as f:
            f.write(b'secret text')
        self.assertIn('CT 테스트 파일이 아니다', self.screen())


if __name__ == '__main__':
    unittest.main()
