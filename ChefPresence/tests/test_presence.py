import json
import struct
import unittest

from presence import frame


class DiscordIPCFrameTests(unittest.TestCase):
    def test_frame_uses_little_endian_opcode_and_length(self):
        data = frame(1, {"cmd": "PING"})
        opcode, size = struct.unpack("<II", data[:8])
        self.assertEqual(opcode, 1)
        self.assertEqual(size, len(data) - 8)
        self.assertEqual(json.loads(data[8:].decode("utf-8")), {"cmd": "PING"})


if __name__ == "__main__":
    unittest.main()
