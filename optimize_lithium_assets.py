"""Create full-resolution, pixel-identical WebP delivery images; keep every PNG.

Requires Pillow with WebP support. Run after updating the original assets and
before build_lithium_lp.py. --check verifies the committed delivery files only.
"""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import argparse
import json

from PIL import Image
from build_lithium_lp import prepare_assets

ROOT = Path(__file__).resolve().parent
ASSETS = ROOT / 'dist' / 'lithium' / 'assets'
REPORT = ROOT / 'lithium-lp' / 'asset-optimization.json'


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def metadata_value(key, value):
    # PNG includes the Exif wrapper; WebP stores the same TIFF payload without it.
    if key == 'exif' and value and value.startswith(b'Exif\x00\x00'):
        return value[6:]
    return value


def optimize(source, check_only):
    target = source.with_suffix('.webp')
    with Image.open(source) as image:
        pixels = image.convert('RGBA')
        metadata = {key: image.info[key] for key in ('icc_profile', 'exif', 'xmp')
                    if key in image.info}
        # Reuse a verified conversion when rerunning the optimizer.
        reusable = False
        if target.exists():
            with Image.open(target) as candidate:
                reusable = (candidate.size == pixels.size
                            and candidate.convert('RGBA').tobytes() == pixels.tobytes()
                            and all(metadata_value(k, candidate.info.get(k)) == metadata_value(k, v)
                                    for k, v in metadata.items()))
        if not reusable:
            if check_only:
                raise ValueError(f'Missing or changed lossless image: {target.name}')
            buffer = BytesIO()
            image.save(buffer, 'WEBP', lossless=True, quality=100, method=6,
                       exact=True, **metadata)
            with Image.open(BytesIO(buffer.getvalue())) as candidate:
                if candidate.size != pixels.size or candidate.convert('RGBA').tobytes() != pixels.tobytes():
                    raise ValueError(f'Pixel mismatch: {source.name}')
            target.write_bytes(buffer.getvalue())
        if target.stat().st_size >= source.stat().st_size:
            raise ValueError(f'No byte savings for {source.name}; keep its PNG reference')
        return {
            'source': source.name,
            'delivery': target.name,
            'width': pixels.width,
            'height': pixels.height,
            'source_bytes': source.stat().st_size,
            'delivery_bytes': target.stat().st_size,
            'source_sha256': digest(source),
            'delivery_sha256': digest(target),
            'rgba_sha256': sha256(pixels.tobytes()).hexdigest(),
            'rgba_identical': True,
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    if not args.check:
        prepare_assets()
    with ThreadPoolExecutor(max_workers=3) as executor:
        entries = list(executor.map(lambda p: optimize(p, args.check), sorted(ASSETS.glob('*.png'))))
    report = {
        'encoding': 'WebP lossless, quality=100, method=6, exact=True',
        'source_bytes': sum(e['source_bytes'] for e in entries),
        'delivery_bytes': sum(e['delivery_bytes'] for e in entries),
        'assets': entries,
    }
    if args.check:
        if json.loads(REPORT.read_text()) != report:
            raise ValueError('Optimization report is stale; rerun without --check')
    else:
        REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    for e in entries:
        print(f"{e['source']}: {e['source_bytes']:,} -> {e['delivery_bytes']:,} bytes; RGBA identical", flush=True)
    print(f"Total: {report['source_bytes']:,} -> {report['delivery_bytes']:,} bytes")


if __name__ == '__main__':
    main()
