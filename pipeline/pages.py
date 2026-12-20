"""Build a static GitHub Pages tree from the reviewed assets, never from a workspace copy."""
import argparse
import hashlib
import json
from pathlib import Path

from pipeline.portable import collect


def build(output):
    _, files = collect()
    for private in ('START.html','READ ME.txt'):
        files.pop(private)
    # Relative assets and interactive links keep working at the project URL.
    files['index.html'] = files['site/explore.html'].replace(
        b'<html lang="en"><head>', b'<html lang="en"><head><base href="./site/explore.html">', 1
    ).replace(b'href="#main"', b'href="../#main"')
    files['.nojekyll'] = b''
    files['checksums.json'] = json.dumps(
        {path: hashlib.sha256(data).hexdigest() for path, data in sorted(files.items())},
        indent=2
    ).encode()
    for path in files:
        if (Path(path).is_absolute() or '..' in Path(path).parts or
                path.startswith(('.github/', '.work/', '.git/')) or
                path.startswith('data/raw/') and path != 'data/raw/cases/trace.json' or
                path in ('CNAME', 'AGENTS.md', 'IDENTITY.md')):
            raise ValueError('Unexpected publication path '+path)
    output.mkdir(parents=True, exist_ok=False)
    for path, data in files.items():
        target = output/path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    print(f'Wrote {len(files)} reviewed files to {output}')


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('destination', type=Path)
    build(cli.parse_args().destination)
