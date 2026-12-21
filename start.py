"""Open the fictional ā.online Test Project locally. No installation or upload."""
from pathlib import Path
import argparse
import hashlib
import webbrowser

root = Path(__file__).resolve().parent
checks = {
    'index.html': 'c4cbe00ada50a79e5b7d12cadd368d6b5b8050fde3fe7f7ee0956091ef1608ba',
    'Sample-kit.zip': '59c3c609724a8de78685662fbb5cd015c9f3be026b2c89c1df4a85eb7344f8ea',
}

def verify():
    for name, expected in checks.items():
        p = root / name
        if p.is_symlink() or not p.is_file():
            raise SystemExit('Missing original file. Download a fresh Test Project copy.')
        data = p.read_bytes()
        if name.endswith('.html'):
            data = data.replace(b'\r\n', b'\n')
        if hashlib.sha256(data).hexdigest() != expected:
            raise SystemExit('Demo file mismatch. Restore both files from the same verified release.')

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true',help='Check local demo files and exit.')
    args = parser.parse_args()
    verify()
    print('Demo files match. Use fictional samples only. Never select real company or customer files.')
    if not args.check:
        page = (root/'index.html').as_uri() + '#customers'
        print('Open', page)
        webbrowser.open(page)
