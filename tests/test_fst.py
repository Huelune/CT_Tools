"""문자열과 파일 첫머리를 맞게 읽는지 본다. 다른 테스트가 쓰는 가짜 문자열 만들기도 여기 있다."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import fst  # noqa: E402


def s(text):
    """문자열 하나를 파일에 적히는 모양으로: fc, 길이, 글자들."""
    body = b''.join(bytes([ord(c)]) if ord(c) < 255 else b'\xff' + ord(c).to_bytes(2, 'little') for c in text)
    size = bytes([len(text)]) if len(text) < 128 else b'\x80' + len(text).to_bytes(2, 'little')
    return b'\xfc' + size + body


def width(line):
    """화면에서 차지하는 칸 수. 한글은 두 칸이다."""
    return sum(2 if ord(c) > 0x7f else 1 for c in line)


class FstTest(unittest.TestCase):
    def test_string_at(self):
        for text in ('abc', '한글 name', 'x' * 300):
            d = s(text) + b'\x00'
            self.assertEqual(fst.string_at(d, 1), (text, len(d) - 1))
        self.assertIsNone(fst.string_at(b'\xfc\x05ab', 1))        # 글자가 모자람
        self.assertIsNone(fst.string_at(b'\xfc\x02a\x01', 1))     # 찍을 수 없는 글자
        self.assertIsNone(fst.string_at(b'\xfc', 1))

    def test_is_ct(self):
        self.assertTrue(fst.is_ct(b'\x00\x01\x05a.b.c@'))
        self.assertFalse(fst.is_ct(b'\x00\x01\x05abcde@'))        # 점이 없음
        self.assertFalse(fst.is_ct(b'\x00\x01\x09a.b'))           # 길이가 모자람
        self.assertFalse(fst.is_ct(b'text'))
        self.assertFalse(fst.is_ct(b''))


if __name__ == '__main__':
    unittest.main()
