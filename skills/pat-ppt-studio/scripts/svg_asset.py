"""Rasterize local SVG icons and custom vector diagrams to crisp transparent PNGs."""
import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from lxml import etree as ET


def parse_svg_size(svg_path):
    """Extract natural width and height from an SVG's viewBox or width/height attributes."""
    raw = Path(svg_path).read_bytes()
    parser = ET.XMLParser(resolve_entities=False, no_network=True, load_dtd=False)
    root = ET.fromstring(raw, parser=parser)
    if root.getroottree().docinfo.doctype:
        raise ValueError('Unexpected DOCTYPE in SVG')

    def num(val):
        if not val:
            return None
        m = re.match(r'^\s*([0-9]+(?:\.[0-9]+)?)', val)
        return float(m.group(1)) if m else None

    w, h = num(root.get('width')), num(root.get('height'))
    vb = root.get('viewBox')
    if vb:
        parts = [float(x) for x in re.split(r'[\s,]+', vb.strip()) if x]
        if len(parts) == 4 and parts[2] > 0 and parts[3] > 0:
            if not w or not h:
                w, h = parts[2], parts[3]
    if not w or not h or w <= 0 or h <= 0:
        w, h = 512.0, 512.0
    return int(round(w)), int(round(h))


def detect_backend(requested='auto'):
    if requested not in ('auto', 'resvg', 'rsvg', 'cairosvg', 'playwright'):
        raise ValueError(f'Unsupported SVG backend: {requested}')
    resvg = shutil.which('resvg')
    rsvg = shutil.which('rsvg-convert')
    has_cairo = False
    try:
        import cairosvg  # noqa: F401
        has_cairo = True
    except (ImportError, OSError):
        pass
    has_pw = False
    try:
        import playwright.sync_api  # noqa: F401
        has_pw = True
    except (ImportError, OSError):
        pass

    avail = {'resvg': bool(resvg), 'rsvg': bool(rsvg), 'cairosvg': has_cairo, 'playwright': has_pw}
    if requested != 'auto':
        if not avail[requested]:
            raise RuntimeError(f'Requested SVG backend is unavailable: {requested}')
        return requested
    for cand in ('resvg', 'rsvg', 'cairosvg', 'playwright'):
        if avail[cand]:
            return cand
    raise RuntimeError(
        'No SVG rasterizer found. Install one of: resvg, librsvg (rsvg-convert), cairosvg, or playwright.'
    )


def _trim_transparent(png_path, pad=4):
    try:
        from PIL import Image
    except ImportError:
        return
    with Image.open(png_path) as im:
        rgba = im.convert('RGBA')
        bbox = rgba.getbbox()
        if not bbox:
            raise ValueError(f'Rendered SVG is completely blank/transparent: {png_path}')
        x0 = max(0, bbox[0] - pad)
        y0 = max(0, bbox[1] - pad)
        x1 = min(rgba.width, bbox[2] + pad)
        y1 = min(rgba.height, bbox[3] + pad)
        rgba.crop((x0, y0, x1, y1)).save(png_path)


def _verify_non_blank(png_path):
    p = Path(png_path)
    if not p.is_file() or p.stat().st_size < 100:
        raise RuntimeError(f'Invalid or empty PNG generated: {png_path}')
    try:
        from PIL import Image
        with Image.open(p) as im:
            if im.convert('RGBA').getbbox() is None:
                raise ValueError(f'Rendered SVG is completely blank/transparent: {png_path}')
    except ImportError:
        pass


def _render_playwright_batch(jobs):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            for job in jobs:
                svg_path = Path(job['input']).resolve()
                out_path = Path(job['output']).resolve()
                out_path.parent.mkdir(parents=True, exist_ok=True)
                nat_w, nat_h = parse_svg_size(svg_path)
                w = int(job.get('width') or nat_w)
                h = int(job.get('height') or round(w * nat_h / nat_w))
                scale = float(job.get('scale', 3))
                svg_text = svg_path.read_text(encoding='utf-8')
                html = (
                    '<!doctype html><html><head><meta charset="utf-8">'
                    '<meta http-equiv="Content-Security-Policy" '
                    'content="default-src \'none\'; style-src \'unsafe-inline\'; img-src data:;">'
                    f'<style>*{{margin:0;padding:0;box-sizing:border-box}}'
                    f'html,body{{width:{w}px;height:{h}px;background:transparent;overflow:hidden}}'
                    f'svg{{display:block;width:{w}px;height:{h}px}}</style></head>'
                    f'<body>{svg_text}</body></html>'
                )
                page = browser.new_page(viewport={'width': w, 'height': h}, device_scale_factor=scale)
                try:
                    page.route('**/*', lambda route: route.abort())
                    page.set_content(html, wait_until='load')
                    page.screenshot(path=str(out_path), omit_background=True)
                finally:
                    page.close()
                if job.get('trim'):
                    _trim_transparent(out_path)
                else:
                    _verify_non_blank(out_path)
        finally:
            browser.close()


def render_svgs(jobs, backend='auto'):
    """Render one or more SVG jobs: [{'input': ..., 'output': ..., 'width'?, 'height'?, 'scale'?, 'trim'?}]."""
    if not jobs:
        raise ValueError('No SVG render jobs supplied')
    chosen = detect_backend(backend)
    for job in jobs:
        if not Path(job['input']).is_file():
            raise FileNotFoundError(f"Missing SVG input: {job['input']}")
        if Path(job['output']).suffix.lower() != '.png':
            raise ValueError(f"Output must be a .png file: {job['output']}")

    if chosen == 'playwright':
        _render_playwright_batch(jobs)
    else:
        for job in jobs:
            src = Path(job['input']).resolve()
            dst = Path(job['output']).resolve()
            dst.parent.mkdir(parents=True, exist_ok=True)
            nat_w, nat_h = parse_svg_size(src)
            scale = float(job.get('scale', 3))
            w = int(round((job.get('width') or nat_w) * scale))
            h = int(round((job.get('height') or round((job.get('width') or nat_w) * nat_h / nat_w)) * scale))
            if chosen == 'resvg':
                res = subprocess.run(['resvg', '--width', str(w), '--height', str(h), str(src), str(dst)],
                                     capture_output=True, text=True, timeout=60)
                if res.returncode != 0:
                    raise RuntimeError(f'resvg failed: {res.stderr.strip()}')
            elif chosen == 'rsvg':
                res = subprocess.run(['rsvg-convert', '-w', str(w), '-h', str(h), '-o', str(dst), str(src)],
                                     capture_output=True, text=True, timeout=60)
                if res.returncode != 0:
                    raise RuntimeError(f'rsvg-convert failed: {res.stderr.strip()}')
            elif chosen == 'cairosvg':
                import cairosvg
                cairosvg.svg2png(url=str(src), write_to=str(dst), output_width=w, output_height=h)
            if job.get('trim'):
                _trim_transparent(dst)
            else:
                _verify_non_blank(dst)

    return {'backend': chosen, 'outputs': [str(Path(j['output']).resolve()) for j in jobs]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', nargs='?', help='Input .svg path (omit when using --batch)')
    parser.add_argument('output', nargs='?', help='Output .png path (omit when using --batch)')
    parser.add_argument('--batch', type=Path, help='JSON file with {"jobs": [{input, output, width?, height?, scale?, trim?}]}')
    parser.add_argument('--width', type=int, help='Logical CSS/SVG width in px before scale')
    parser.add_argument('--height', type=int, help='Logical CSS/SVG height in px before scale')
    parser.add_argument('--scale', type=float, default=3.0, help='Supersampling scale factor (default: 3.0)')
    parser.add_argument('--trim', action='store_true', help='Trim transparent margins around graphic')
    parser.add_argument('--backend', choices=['auto', 'resvg', 'rsvg', 'cairosvg', 'playwright'], default='auto')
    args = parser.parse_args()
    try:
        if args.batch:
            spec = json.loads(args.batch.read_text(encoding='utf-8-sig'))
            jobs = spec['jobs'] if isinstance(spec, dict) and 'jobs' in spec else spec
            if not isinstance(jobs, list) or not jobs:
                raise ValueError('Batch manifest must contain a non-empty jobs list')
        else:
            if not args.input or not args.output:
                raise ValueError('Provide input.svg and output.png, or use --batch manifest.json')
            jobs = [{
                'input': args.input,
                'output': args.output,
                'width': args.width,
                'height': args.height,
                'scale': args.scale,
                'trim': args.trim,
            }]
        result = render_svgs(jobs, backend=args.backend)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError, ET.XMLSyntaxError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    sys.exit(main())
