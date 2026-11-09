"""Build only the separate lithium LP. Never modify the existing repair page."""
from pathlib import Path
from hashlib import sha256
import json
import re
import shutil

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / 'lithium-lp'
DESTINATION = ROOT / 'dist' / 'lithium'
shared_assets = {
    'rv-base-lab-official-logo.png': 'rv-base-lab-official-logo.png',
    'line-brand-icon.png': 'line-brand-icon.png',
    'manga-line-worry-appliances-v2.png': 'family-appliances.png',
    'manga-line-worry-comfort-v1.png': 'family-comfort.png',
    'manga-line-service-electrical-v1.png': 'electrical-inspection.png',
    'manga-line-flow-guide-listen-v1.png': 'mechanic-guide.png',
}

def prepare_assets():
    DESTINATION.mkdir(exist_ok=True)
    (DESTINATION / 'assets').mkdir(exist_ok=True)
    for source, destination in shared_assets.items():
        shutil.copy2(ROOT / 'dist' / 'assets' / source, DESTINATION / 'assets' / destination)
    for name in ('camp-lights-on.png', 'camp-lights-off.png',
                 'charging-driving-v1.png', 'charging-home-v1.png', 'charging-solar-v1.png'):
        if not (DESTINATION / 'assets' / name).is_file():
            raise FileNotFoundError(f'Missing generated LP image: {name}')


def build():
    prepare_assets()
    # Keep image replacements from accidentally shipping an outdated WebP.
    report = json.loads((SOURCE / 'asset-optimization.json').read_text())
    for entry in report['assets']:
        for key in ('source', 'delivery'):
            asset = DESTINATION / 'assets' / entry[key]
            if not asset.is_file() or sha256(asset.read_bytes()).hexdigest() != entry[f'{key}_sha256']:
                raise ValueError(f'Update lossless images with optimize_lithium_assets.py: {entry[key]}')
    html = (SOURCE / 'index.html').read_text()
    for reference in set(re.findall(r'(?:src|href)="(assets/[^"?]+)', html)):
        if not (DESTINATION / reference).is_file():
            raise FileNotFoundError(f'Missing LP asset: {reference}')
    for name in ('index.html', 'styles.css', 'app.js'):
        shutil.copy2(SOURCE / name, DESTINATION / name)
    print('Built dist/lithium/. Existing dist/index.html and repair assets are unchanged.')


if __name__ == '__main__':
    build()
