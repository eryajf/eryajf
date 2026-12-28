"""Refresh profile cards daily or mirror README badges after update-my-badges."""
import argparse
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
IMAGES = ROOT / 'images'
CARDS = {
    'immortality': ('https://github-immortality.vercel.app/api?username=eryajf', '名望'),
    'kodama': ('https://kodama-sigma.vercel.app/eryajf.svg?theme=shore&tint=lang&species=sakura', '@eryajf'),
    'trendshift': ('https://trendshift.io/api/badge/developers/1903', 'GITHUB TRENDING'),
}


def download(url):
    return subprocess.check_output([
        'curl', '-fsSL', '--proto', '=https', '--retry', '2', '--max-time', '30',
        '--max-filesize', '1048576', url,
    ])


def refresh(name):
    url, marker = CARDS[name]
    path = IMAGES / f'{name}.svg'
    try:
        data = download(url)
        svg = ET.fromstring(data)
        if (svg.tag != '{http://www.w3.org/2000/svg}svg' or marker not in ''.join(svg.itertext())
                or re.search(rb'(?i)<script|\son\w+\s*=|(?:href|src)=[\"\'](?!#)|@import|<!DOCTYPE', data)):
            raise ValueError('unexpected SVG')
    except (subprocess.CalledProcessError, ET.ParseError, ValueError) as exc:
        if not path.exists():
            raise
        print(f'::warning::Keeping previous {name} card ({exc})')
        return
    path.write_bytes(data.rstrip() + b'\n')


def mirror_badges():
    readme = ROOT / 'README.md'
    text = readme.read_text()
    directory = IMAGES / 'badges'
    directory.mkdir(exist_ok=True)
    prefix = 'https://my-badges.github.io/my-badges/'

    def localize(match):
        filename = match[1]
        path = directory / filename
        if not path.exists():
            data = download(prefix + filename)
            if not data.startswith(b'\x89PNG\r\n\x1a\n') or not data.endswith(b'IEND\xaeB`\x82'):
                raise ValueError(f'Invalid PNG: {filename}')
            path.write_bytes(data)
        return './images/badges/' + filename

    updated = re.sub(re.escape(prefix) + r'([\w+-]+\.png)', localize, text)
    if prefix in updated:
        raise ValueError('Unsupported badge URL')
    if updated != text:
        readme.write_text(updated)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['cards', 'badges'])
    if parser.parse_args().action == 'badges':
        mirror_badges()
    else:
        with ThreadPoolExecutor(max_workers=3) as pool:
            list(pool.map(refresh, CARDS))
