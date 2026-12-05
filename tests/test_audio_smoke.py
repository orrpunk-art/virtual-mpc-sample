import struct
import unittest

from tools.audio_smoke import compare


class CaptureTests(unittest.TestCase):
    def test_frame_integrity_and_channel_order(self):
        pairs = [(120, -250), (180, -300), (260, -410)]
        source = b"".join(struct.pack("<hh", *pair) for pair in pairs)
        output = b"".join(struct.pack("<hh", left - 1, right + 1) for left, right in pairs)
        compare(source, bytes(16) + output + bytes(16))
        swapped = b"".join(struct.pack("<hh", right + 1, left - 1) for left, right in pairs)
        for capture, message in [(bytes(len(output)), "silent"), (swapped, "swapped"),
                                 (output[:4] + output[8:], "lost")]:
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                compare(source, capture)
