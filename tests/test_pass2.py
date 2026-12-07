import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pass2 import generate_object_code


class Pass2Tests(unittest.TestCase):
    def test_compr(self):
        self.assertEqual(generate_object_code('COMPR', 'A,S'), 'A004')

    def test_clear(self):
        self.assertEqual(generate_object_code('CLEAR', 'X'), 'B410')

    def test_stl_pc_relative(self):
        self.assertEqual(generate_object_code('STL', 'RETADR', 0, {'RETADR': 0x30}), '17202D')

    def test_immediate(self):
        self.assertEqual(generate_object_code('LDA', '#5'), '010005')

    def test_rsub(self):
        self.assertEqual(generate_object_code('RSUB'), '4F0000')

    def test_undefined_symbol(self):
        with self.assertRaises(ValueError):
            generate_object_code('STL', 'MISSING')

    def test_negative_pc_displacement(self):
        self.assertEqual(generate_object_code('J', 'LOOP', 0x103, {'LOOP': 0x100}), '3F2FFA')


if __name__ == '__main__':
    unittest.main()
