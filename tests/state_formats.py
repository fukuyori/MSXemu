"""Build genuine old layouts when testing SIGMSX02 migrations."""
import struct
import zlib

FM_BYTES = 8192


def crc(data):
    struct.pack_into('<I', data, 8, len(data))
    struct.pack_into('<I', data, 32, zlib.crc32(data[64:]))
    struct.pack_into('<I', data, 36, zlib.crc32(data[:36]))
    return data


def sigmsx02(data):
    data = bytearray(data)
    if data[:8] == b'SIGMSX03':
        assert data[40] == 2 and len(data) > FM_BYTES+64
        del data[-FM_BYTES:]
        data[:8] = b'SIGMSX02'
        struct.pack_into('<I', data, 28, struct.unpack_from('<I', data, 28)[0]-1)
        crc(data)
    assert data[:8] == b'SIGMSX02'
    return data


def rgb_start(data):
    return len(data)-(FM_BYTES if data[:8] == b'SIGMSX03' else 0)-434176
