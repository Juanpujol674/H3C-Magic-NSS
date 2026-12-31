"""Reject the legacy MP03.3, single-UBI or wrong-board image in CI."""
from pathlib import Path
import sys
import struct
import zlib

image = Path(sys.argv[1]).read_bytes()
peb = 131072
assert 0 < len(image) <= 322 * peb and len(image) % peb == 0
kernel = {}
for i in range(0, len(image), peb):
    block = image[i:i + peb]
    assert block[:4] == b"UBI#"
    assert struct.unpack_from(">II", block, 16) == (2048, 4096)
    assert block[2048:2052] == b"UBI!"
    for header in (block, block[2048:]):
        assert zlib.crc32(header[:60]) ^ 0xffffffff == int.from_bytes(header[60:64], "big")
    vol, seq = struct.unpack_from(">II", block, 2056)
    if vol == 0:
        assert seq not in kernel
        kernel[seq] = block[4096:]
fit = b"".join(kernel[i] for i in range(len(kernel)))
assert fit.startswith(b"\xd0\x0d\xfe\xed")
assert fit.count(b"config@mp02.1\0") >= 2 and b"config@mp03.3" not in fit
assert b"aifeixun,cmlyq706x\0" in fit and b"qcom,smem-part\0" in fit
print("CMLYQ706X MP02.1 SMEM FIT verified:", len(image), "bytes")
