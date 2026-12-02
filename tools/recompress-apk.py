#!/usr/bin/env python3
"""Optimize the Deflate stream around a freshly built APK v3 archive."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import zlib


def main():
    compressor, filename = sys.argv[1:]
    apk = Path(filename)
    original = apk.read_bytes()
    # OpenWrt 25.12 apk mkpkg emits ADBc, algorithm 1 (Deflate), level 9.
    header = b'ADBc\x01\x09'
    if not original.startswith(header):
        raise ValueError(f'Unexpected APK compression format: {apk.name}')
    signed_stream = zlib.decompress(original[len(header):], -15)
    if not signed_stream.startswith(b'ADB.'):
        raise ValueError(f'Unexpected APK payload format: {apk.name}')
    with TemporaryDirectory() as work:
        payload = Path(work) / 'payload'
        payload.write_bytes(signed_stream)
        compact = subprocess.check_output([compressor, '--deflate', '--i15', '-c', payload])
    if zlib.decompress(compact, -15) != signed_stream:
        raise ValueError(f'Recompression changed the signed stream: {apk.name}')
    if len(compact) + len(header) < len(original):
        apk.write_bytes(header + compact)
        print(f'{apk.name}: {len(original)} -> {apk.stat().st_size} bytes')


if __name__ == '__main__':
    main()
