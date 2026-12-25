"""Render local PPTX slides to PNGs, contact sheets, blur-hierarchy views, and click-state strips."""
import argparse
import errno
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path

from review import build as build_review_html


def detect_backend(requested='auto'):
    if requested not in ('auto', 'libreoffice', 'powerpoint'):
        raise ValueError(f'Unsupported backend: {requested}')
    soffice = shutil.which('soffice') or shutil.which('libreoffice')
    has_mac_ppt = (platform.system() == 'Darwin' and
                   Path('/Applications/Microsoft PowerPoint.app').exists())
    if requested == 'libreoffice':
        if not soffice:
            raise RuntimeError('LibreOffice (soffice) was not found on PATH')
        return 'libreoffice', soffice
    if requested == 'powerpoint':
        if not has_mac_ppt:
            raise RuntimeError('Microsoft PowerPoint.app was not found under /Applications')
        return 'powerpoint', '/Applications/Microsoft PowerPoint.app'
    # Auto preference: macOS native PowerPoint preserves Office CJK fonts & layout best;
    # fall back to LibreOffice on Linux/Windows or macOS without PowerPoint.
    if has_mac_ppt:
        return 'powerpoint', '/Applications/Microsoft PowerPoint.app'
    if soffice:
        return 'libreoffice', soffice
    raise RuntimeError(
        'No PPTX-to-PDF renderer found. Install LibreOffice (soffice) or Microsoft PowerPoint (macOS).'
    )


def _applescript_quote(text):
    return text.replace('\\', '\\\\').replace('"', '\\"')


def _has_hidden_segment(path):
    return any(part.startswith('.') and part not in ('.', '..') for part in Path(path).resolve().parts)


def _powerpoint_stage_dir(parent):
    # macOS PowerPoint rejects opening/saving inside hidden dot-folders (e.g. ~/.gemini, ~/.codex) with -9074.
    base = Path(parent).resolve()
    if _has_hidden_segment(base):
        base = Path(tempfile.gettempdir()).resolve()
    base.mkdir(parents=True, exist_ok=True)
    return Path(tempfile.mkdtemp(prefix='_pat_ppt_render_', dir=str(base)))


def _build_powerpoint_applescript(staged_pptx, staged_pdf, timeout):
    src_q = _applescript_quote(str(staged_pptx))
    pdf_q = _applescript_quote(str(staged_pdf))
    name_q = _applescript_quote(staged_pptx.name)
    as_timeout = max(15, int(timeout) - 5)
    return f'''
with timeout of {as_timeout} seconds
    tell application "Microsoft PowerPoint"
        open POSIX file "{src_q}"
        set targetPres to missing value
        repeat 10 times
            delay 0.3
            try
                set totalPres to count of presentations
                repeat with i from 1 to totalPres
                    set cand to presentation i
                    if (name of cand as string) is "{name_q}" then
                        set targetPres to cand
                        exit repeat
                    end if
                end repeat
            end try
            if targetPres is not missing value then exit repeat
        end repeat
        if targetPres is missing value then
            error "Staged presentation not found in PowerPoint: {name_q}" number -1728
        end if
        try
            save targetPres in POSIX file "{pdf_q}" as save as PDF
        on error errMsg number errNum
            try
                close targetPres saving no
            end try
            error errMsg number errNum
        end try
        close targetPres saving no
    end tell
end timeout
'''


def _move_new_file(src, dst):
    src = Path(src)
    dst = Path(dst)
    if dst.is_dir():
        raise IsADirectoryError(f'Target path is a directory: {dst}')
    try:
        os.link(src, dst)
    except FileExistsError:
        raise FileExistsError(f'Refusing to overwrite existing file: {dst}') from None
    except OSError as exc:
        fallback_errnos = {getattr(errno, name, None) for name in ('EXDEV', 'EPERM', 'ENOTSUP', 'EOPNOTSUPP')}
        if exc.errno not in fallback_errnos:
            raise
        with src.open('rb') as in_fh:
            try:
                out_fh = dst.open('xb')
            except FileExistsError:
                raise FileExistsError(f'Refusing to overwrite existing file: {dst}') from None
            try:
                with out_fh:
                    shutil.copyfileobj(in_fh, out_fh)
            except BaseException:
                dst.unlink(missing_ok=True)
                raise
    src.unlink()


def _acquire_ppt_lock():
    try:
        import fcntl
        lock_file = Path(tempfile.gettempdir()) / 'pat_ppt_studio_powerpoint.lock'
        fh = lock_file.open('a+')
        fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
        return fh
    except Exception:
        return None


def _release_ppt_lock(fh):
    if fh is None:
        return
    try:
        import fcntl
        fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
    finally:
        fh.close()


def pptx_to_pdf(source, pdf_path, backend='auto', timeout=45):
    source = Path(source).resolve()
    pdf_path = Path(pdf_path).resolve()
    if not source.is_file():
        raise FileNotFoundError(f'Missing source PPTX: {source}')
    if pdf_path == source:
        raise ValueError(f'Output PDF path conflicts with source PPTX: {pdf_path}')
    if pdf_path.is_dir():
        raise IsADirectoryError(f'Output PDF path is a directory: {pdf_path}')
    if pdf_path.exists():
        raise FileExistsError(f'Refusing to overwrite existing PDF: {pdf_path}')
    pdf_path.parent.mkdir(parents=True, exist_ok=True)

    kind, binary = detect_backend(backend)
    if kind == 'libreoffice':
        with tempfile.TemporaryDirectory(prefix='pat_ppt_lo_') as tmp:
            cmd = [binary, '--headless', '--convert-to', 'pdf', '--outdir', tmp, str(source)]
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=max(timeout, 90))
            if res.returncode != 0:
                raise RuntimeError(f'LibreOffice PDF export failed: {res.stderr.strip() or res.stdout.strip()}')
            generated = Path(tmp) / (source.stem + '.pdf')
            if not generated.is_file():
                raise RuntimeError('LibreOffice exited 0 but did not produce a PDF')
            _move_new_file(generated, pdf_path)
        return kind

    # macOS Microsoft PowerPoint AppleScript: stage a unique copy so repeated renders never
    # collide with an already-open presentation, and only save/close the matched staged deck.
    stage = _powerpoint_stage_dir(pdf_path.parent)
    staged_pptx = stage / f'_pat_stage_{uuid.uuid4().hex[:12]}.pptx'
    staged_pdf = stage / f'_pat_out_{uuid.uuid4().hex[:8]}.pdf'
    lock_fh = _acquire_ppt_lock()
    try:
        shutil.copy2(source, staged_pptx)
        script = _build_powerpoint_applescript(staged_pptx, staged_pdf, timeout)
        try:
            res = subprocess.run(['osascript', '-e', script], capture_output=True, text=True, timeout=timeout)
        except subprocess.TimeoutExpired as exc:
            if backend == 'auto' and (shutil.which('soffice') or shutil.which('libreoffice')):
                return pptx_to_pdf(source, pdf_path, backend='libreoffice', timeout=timeout)
            raise RuntimeError(
                'PowerPoint PDF export timed out (screen locked or modal dialog open in PowerPoint). '
                'Unlock/dismiss PowerPoint or install LibreOffice (soffice) for headless rendering.'
            ) from exc
        if res.returncode != 0 or not staged_pdf.is_file():
            detail = res.stderr.strip() or res.stdout.strip() or 'PDF not written'
            if backend == 'auto' and (shutil.which('soffice') or shutil.which('libreoffice')):
                return pptx_to_pdf(source, pdf_path, backend='libreoffice', timeout=timeout)
            hint = ''
            if '-9074' in detail:
                hint = ' (PowerPoint is busy or showing a modal dialog; dismiss it or install LibreOffice `soffice`)'
            raise RuntimeError(f'PowerPoint PDF export failed: {detail}{hint}')
        _move_new_file(staged_pdf, pdf_path)
    finally:
        _release_ppt_lock(lock_fh)
        shutil.rmtree(stage, ignore_errors=True)
    return kind


def pdf_to_pngs(pdf_path, out_dir, prefix='slide', dpi=150):
    pdf_path = Path(pdf_path).resolve()
    out_dir = Path(out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    outputs = []
    try:
        import fitz  # PyMuPDF
        doc = fitz.open(str(pdf_path))
        try:
            scale = dpi / 72.0
            mat = fitz.Matrix(scale, scale)
            for idx, page in enumerate(doc, 1):
                pix = page.get_pixmap(matrix=mat, alpha=False)
                dest = out_dir / f'{prefix}-{idx:02d}.png'
                pix.save(str(dest))
                outputs.append(dest)
        finally:
            doc.close()
        return outputs, 'pymupdf'
    except ImportError:
        pass

    pdftoppm = shutil.which('pdftoppm')
    if pdftoppm:
        with tempfile.TemporaryDirectory(prefix=f'_pat_pdftoppm_{prefix}_', dir=str(out_dir)) as tmp_dir:
            stem = Path(tmp_dir) / 'page'
            res = subprocess.run(
                [pdftoppm, '-png', '-r', str(dpi), str(pdf_path), str(stem)],
                capture_output=True, text=True, timeout=120
            )
            if res.returncode != 0:
                raise RuntimeError(f'pdftoppm failed: {res.stderr.strip()}')
            raw_files = sorted(Path(tmp_dir).glob('page-*.png'))
            for idx, raw in enumerate(raw_files, 1):
                dest = out_dir / f'{prefix}-{idx:02d}.png'
                raw.replace(dest)
                outputs.append(dest)
        return outputs, 'pdftoppm'

    raise RuntimeError('No PDF-to-PNG engine found. Install PyMuPDF (pip install pymupdf) or poppler (pdftoppm).')


def make_contact_sheet(images, output, cols=2, tile_width=900, blur=False, labels=None):
    """Stitch slide PNGs into a numbered grid sheet (normal or grayscale-blurred hierarchy check)."""
    try:
        from PIL import Image, ImageDraw, ImageFilter, ImageOps
    except ImportError as exc:
        raise RuntimeError('Pillow is required for contact sheets (pip install pillow)') from exc
    if not images:
        raise ValueError('No images provided for contact sheet')

    cols = max(1, min(cols, len(images)))
    rows = (len(images) + cols - 1) // cols
    pad = 24
    label_h = 30
    first = Image.open(images[0])
    aspect = first.height / first.width
    first.close()
    tile_h = int(round(tile_width * aspect))
    canvas_w = pad + cols * (tile_width + pad)
    canvas_h = pad + rows * (tile_h + label_h + pad)
    bg = (242, 242, 238)
    sheet = Image.new('RGB', (canvas_w, canvas_h), bg)
    draw = ImageDraw.Draw(sheet)

    for idx, path in enumerate(images):
        r, c = divmod(idx, cols)
        x = pad + c * (tile_width + pad)
        y = pad + r * (tile_h + label_h + pad)
        with Image.open(path) as im:
            im = im.convert('RGB').resize((tile_width, tile_h), Image.Resampling.LANCZOS)
            if blur:
                im = ImageOps.grayscale(im).filter(ImageFilter.GaussianBlur(radius=6)).convert('RGB')
            # Subtle 1px frame
            draw.rectangle([x - 1, y - 1, x + tile_width, y + tile_h], outline=(196, 200, 206), width=1)
            sheet.paste(im, (x, y))
        tag = labels[idx] if labels and idx < len(labels) else f'{idx + 1:02d} / {len(images):02d}'
        draw.text((x + 2, y + tile_h + 7), tag, fill=(72, 78, 86))

    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(str(output))
    return output


def render_deck(source, out_dir, dpi=150, backend='auto', sheet=False, blur=False,
                html=None, click_frames=None, keep_pdf=False):
    source = Path(source).resolve()
    out_dir = Path(out_dir).resolve()
    if not source.is_file():
        raise FileNotFoundError(f'Missing source PPTX: {source}')
    if out_dir.exists() and not out_dir.is_dir():
        raise NotADirectoryError(f'Output directory path is not a directory: {out_dir}')

    kept_pdf_path = (out_dir / (source.stem + '.pdf')).resolve() if keep_pdf else None
    if kept_pdf_path is not None:
        if kept_pdf_path == source:
            raise ValueError(f'Output PDF path conflicts with source PPTX: {kept_pdf_path}')
        if kept_pdf_path.is_dir():
            raise IsADirectoryError(f'Output PDF path is a directory: {kept_pdf_path}')
        if kept_pdf_path.exists():
            raise FileExistsError(f'Refusing to overwrite existing PDF: {kept_pdf_path}')

    html_path = None
    if html:
        html_path = Path(html)
        if not html_path.is_absolute():
            html_path = out_dir / html_path
        html_path = html_path.resolve()
        if html_path == source:
            raise ValueError(f'Review HTML path conflicts with source PPTX: {html_path}')
        if kept_pdf_path is not None and html_path == kept_pdf_path:
            raise ValueError(f'Review HTML path conflicts with output PDF: {html_path}')
        if html_path.is_dir():
            raise IsADirectoryError(f'Review HTML path is a directory: {html_path}')
        if html_path.suffix.lower() != '.html':
            raise ValueError(f'Review HTML path must end with .html: {html_path}')
        if html_path.exists():
            raise FileExistsError(f'Refusing to overwrite existing HTML: {html_path}')

    out_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='_pat_pdf_', dir=str(out_dir)) as tmp_pdf_dir:
        tmp_pdf = Path(tmp_pdf_dir) / f'{source.stem}_{uuid.uuid4().hex[:8]}.pdf'
        used_backend = pptx_to_pdf(source, tmp_pdf, backend=backend)
        slides_png, png_engine = pdf_to_pngs(tmp_pdf, out_dir, prefix='slide', dpi=dpi)
        if kept_pdf_path is not None:
            _move_new_file(tmp_pdf, kept_pdf_path)

    report = {
        'source': str(source),
        'backend': used_backend,
        'png_engine': png_engine,
        'slides': [str(p) for p in slides_png],
    }

    if sheet:
        sheet_path = out_dir / 'contact-sheet.png'
        make_contact_sheet(slides_png, sheet_path, cols=2 if len(slides_png) <= 6 else 3, blur=False)
        report['contact_sheet'] = str(sheet_path)
    if blur:
        blur_path = out_dir / 'blur-sheet.png'
        make_contact_sheet(slides_png, blur_path, cols=2 if len(slides_png) <= 6 else 3, blur=True)
        report['blur_sheet'] = str(blur_path)
    if html_path is not None:
        html_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_html = html_path.parent / f'_pat_html_{uuid.uuid4().hex[:10]}.tmp.html'
        try:
            build_review_html(slides_png, tmp_html)
            _move_new_file(tmp_html, html_path)
        finally:
            if tmp_html.exists():
                tmp_html.unlink()
        report['review_html'] = str(html_path)

    if click_frames:
        from motion import build_storyboard_deck
        report['click_frames'] = {}
        for page_num in click_frames:
            with tempfile.TemporaryDirectory(prefix=f'_tmp_storyboard_{page_num}_', dir=str(out_dir)) as tmp_dir_str:
                tmp_dir = Path(tmp_dir_str)
                sb_pptx = tmp_dir / f'slide-{page_num:02d}-storyboard.pptx'
                sb_pdf = tmp_dir / f'slide-{page_num:02d}-storyboard.pdf'
                labels = build_storyboard_deck(source, page_num, sb_pptx)
                pptx_to_pdf(sb_pptx, sb_pdf, backend=used_backend)
                frame_pngs, _ = pdf_to_pngs(sb_pdf, tmp_dir, prefix=f'slide-{page_num:02d}-step', dpi=dpi)
                renamed = []
                for idx, fp in enumerate(frame_pngs):
                    target = out_dir / f'slide-{page_num:02d}-frame-{idx:02d}.png'
                    fp.replace(target)
                    renamed.append(target)
                entry = {'labels': labels, 'frames': [str(p) for p in renamed]}
                try:
                    strip = out_dir / f'slide-{page_num:02d}-clicks-sheet.png'
                    make_contact_sheet(renamed, strip, cols=2, tile_width=840, blur=False, labels=labels)
                    entry['sheet'] = str(strip)
                except RuntimeError:
                    pass
                report['click_frames'][str(page_num)] = entry
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('deck', type=Path, help='Local .pptx file to render')
    parser.add_argument('out_dir', type=Path, help='Directory for rendered PNGs and sheets')
    parser.add_argument('--dpi', type=int, default=150, help='PNG resolution (default: 150)')
    parser.add_argument('--backend', choices=['auto', 'powerpoint', 'libreoffice'], default='auto')
    parser.add_argument('--sheet', action='store_true', help='Generate contact-sheet.png')
    parser.add_argument('--blur', action='store_true', help='Generate grayscale blurred blur-sheet.png')
    parser.add_argument('--html', help='Also build offline review HTML (path or filename under out_dir)')
    parser.add_argument('--click-frames', help='Comma-separated 1-based animated slide numbers to expand into Frame 0..N previews')
    parser.add_argument('--keep-pdf', action='store_true', help='Keep the intermediate PDF alongside PNGs')
    args = parser.parse_args()
    try:
        pages = None
        if args.click_frames:
            pages = [int(v.strip()) for v in args.click_frames.split(',') if v.strip()]
        result = render_deck(
            args.deck, args.out_dir, dpi=args.dpi, backend=args.backend,
            sheet=args.sheet, blur=args.blur, html=args.html,
            click_frames=pages, keep_pdf=args.keep_pdf,
        )
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
