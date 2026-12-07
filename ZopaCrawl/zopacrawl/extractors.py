"""Content extractors: HTML->Markdown/structured JSON, PDF/DOCX/OCR with magic-byte validation & quarantine."""
from __future__ import annotations

import hashlib
import io
import json
import re
import time
import zipfile
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urljoin

from .core import MAX_BYTES, CrawlError, PolicyError, neutralize_prompt_injection

_EXECUTABLE_SIGNATURES: tuple[bytes, ...] = (
    b'MZ',
    b'\x7fELF',
    b'#!/',
    b'<?php',
)


def validate_binary_asset(
    data: bytes,
    declared_mime: str,
    *,
    max_bytes: int = MAX_BYTES,
    quarantine_dir: Path | None = None,
    filename: str = '',
) -> dict[str, Any]:
    """
    Validate magic bytes, MIME alignment, and byte cap.
    Quarantines rejected/suspicious payloads with SHA-256 metadata.
    """
    if len(data) > max_bytes:
        _quarantine_artifact(quarantine_dir, data[:4096], filename, declared_mime, 'exceeds_byte_cap')
        raise CrawlError('asset exceeds byte cap')

    for sig in _EXECUTABLE_SIGNATURES:
        if data.startswith(sig):
            _quarantine_artifact(quarantine_dir, data, filename, declared_mime, 'executable_signature_blocked')
            raise PolicyError('executable payload blocked')

    mime = (declared_mime or '').split(';', 1)[0].strip().lower()
    detected = _detect_magic_type(data)
    expected_map = {
        'application/pdf': 'pdf',
        'application/vnd.openxmlformats-officedocument.wordprocessingml.document': 'docx',
        'image/png': 'png',
        'image/jpeg': 'jpeg',
        'image/jpg': 'jpeg',
        'audio/mpeg': 'mp3',
        'audio/mp3': 'mp3',
        'audio/wav': 'wav',
        'audio/x-wav': 'wav',
        'audio/ogg': 'ogg',
    }
    expected = expected_map.get(mime)
    if expected is None:
        _quarantine_artifact(quarantine_dir, data, filename, mime, 'unsupported_mime')
        raise CrawlError(f'unsupported asset MIME: {mime}')
    if detected != expected:
        _quarantine_artifact(quarantine_dir, data, filename, mime, f'magic_mismatch:{detected}!= {expected}')
        raise PolicyError(f'magic-byte mismatch for {mime}: detected {detected}')

    return {
        'ok': True,
        'mime': mime,
        'detected_type': detected,
        'size_bytes': len(data),
        'sha256': hashlib.sha256(data).hexdigest(),
    }


def _detect_magic_type(data: bytes) -> str:
    if data.startswith(b'%PDF-'):
        return 'pdf'
    if data.startswith(b'PK\x03\x04'):
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as zf:
                if 'word/document.xml' in zf.namelist():
                    return 'docx'
        except Exception:
            return 'zip_invalid'
        return 'zip'
    if data.startswith(b'\x89PNG\r\n\x1a\n'):
        return 'png'
    if data.startswith(b'\xff\xd8\xff'):
        return 'jpeg'
    if data.startswith(b'ID3') or (len(data) >= 2 and data[0] == 0xFF and (data[1] & 0xE0) == 0xE0):
        return 'mp3'
    if data.startswith(b'RIFF') and len(data) >= 12 and data[8:12] == b'WAVE':
        return 'wav'
    if data.startswith(b'OggS'):
        return 'ogg'
    return 'unknown'


def _quarantine_artifact(
    quarantine_dir: Path | None,
    data: bytes,
    filename: str,
    mime: str,
    reason: str,
) -> None:
    if quarantine_dir is None:
        return
    try:
        quarantine_dir.mkdir(parents=True, exist_ok=True)
        digest = hashlib.sha256(data).hexdigest()
        safe_name = re.sub(r'[^A-Za-z0-9._-]+', '_', filename or 'artifact')[:60]
        target = quarantine_dir / f'{digest[:16]}_{safe_name}.quarantine'
        target.write_bytes(data[:MAX_BYTES])
        meta = {
            'sha256': digest,
            'mime': mime,
            'reason': reason,
            'quarantined_at': int(time.time()),
            'size_bytes': len(data),
        }
        (quarantine_dir / f'{digest[:16]}_{safe_name}.json').write_text(
            json.dumps(meta, ensure_ascii=False, indent=2),
            encoding='utf-8',
        )
    except Exception:
        pass


class _StructuredHTMLParser(HTMLParser):
    skip_tags = {'script', 'style', 'noscript', 'template', 'svg', 'iframe'}

    def __init__(self, base_url: str = '') -> None:
        super().__init__(convert_charrefs=True)
        self.base_url = base_url
        self.skip: list[str] = []
        self.in_title = False
        self.title_parts: list[str] = []
        self.meta: dict[str, str] = {}
        self.opengraph: dict[str, str] = {}
        self.headings: list[dict[str, Any]] = []
        self._heading_level: int | None = None
        self._heading_buf: list[str] = []
        self.tables: list[list[list[str]]] = []
        self._in_table = False
        self._cur_table: list[list[str]] = []
        self._cur_row: list[str] = []
        self._in_cell = False
        self._cell_buf: list[str] = []
        self.links: list[str] = []
        self.media: dict[str, list[str]] = {'images': [], 'audio': [], 'video': []}
        self._md_parts: list[str] = []
        self._text_parts: list[str] = []
        self._in_a = False
        self._a_href = ''
        self._a_text: list[str] = []

    def _resolve(self, url: str) -> str:
        u = (url or '').strip()
        if not u:
            return ''
        return urljoin(self.base_url, u) if self.base_url else u

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        attr_map = {k.lower(): (v or '') for k, v in attrs}
        if t in self.skip_tags:
            self.skip.append(t)
            return
        if self.skip:
            return

        if t == 'meta':
            name = (attr_map.get('name') or attr_map.get('property') or '').strip().lower()
            content = attr_map.get('content', '').strip()
            if name and content:
                if name.startswith('og:'):
                    self.opengraph[name] = content[:400]
                else:
                    self.meta[name] = content[:400]
            return

        if t == 'title':
            self.in_title = True
            return

        if t in {'h1', 'h2', 'h3', 'h4', 'h5', 'h6'}:
            self._heading_level = int(t[1])
            self._heading_buf = []
            self._md_parts.append(f"\n{'#' * self._heading_level} ")
            self._text_parts.append('\n')
            return

        if t == 'a':
            href = self._resolve(attr_map.get('href', ''))
            if href and len(self.links) < 150:
                self.links.append(href)
            self._in_a = True
            self._a_href = href
            self._a_text = []
            return

        if t == 'img':
            src = self._resolve(attr_map.get('src', ''))
            if src and src not in self.media['images'] and len(self.media['images']) < 50:
                self.media['images'].append(src)
            return

        if t == 'audio':
            src = self._resolve(attr_map.get('src', ''))
            if src and src not in self.media['audio'] and len(self.media['audio']) < 30:
                self.media['audio'].append(src)
            return

        if t == 'video':
            src = self._resolve(attr_map.get('src', ''))
            if src and src not in self.media['video'] and len(self.media['video']) < 30:
                self.media['video'].append(src)
            return

        if t == 'source':
            src = self._resolve(attr_map.get('src', ''))
            stype = attr_map.get('type', '').lower()
            if src:
                bucket = 'video' if 'video' in stype else ('audio' if 'audio' in stype else '')
                if bucket and src not in self.media[bucket] and len(self.media[bucket]) < 30:
                    self.media[bucket].append(src)
            return

        if t == 'li':
            self._md_parts.append('\n- ')
            self._text_parts.append('\n')
        elif t in {'p', 'br', 'div', 'section', 'article'}:
            self._md_parts.append('\n')
            self._text_parts.append('\n')
        elif t == 'table':
            self._in_table = True
            self._cur_table = []
        elif t == 'tr' and self._in_table:
            self._cur_row = []
            self._text_parts.append('\n')
        elif t in {'td', 'th'} and self._in_table:
            self._in_cell = True
            self._cell_buf = []

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if self.skip:
            if t == self.skip[-1]:
                self.skip.pop()
            return
        if t == 'title':
            self.in_title = False
        elif t in {'h1', 'h2', 'h3', 'h4', 'h5', 'h6'} and self._heading_level is not None:
            htext = re.sub(r'\s+', ' ', ''.join(self._heading_buf)).strip()
            if htext:
                self.headings.append({'level': self._heading_level, 'text': htext[:240]})
            self._heading_level = None
            self._heading_buf = []
            self._md_parts.append('\n')
            self._text_parts.append('\n')
        elif t == 'a' and self._in_a:
            label = re.sub(r'\s+', ' ', ''.join(self._a_text)).strip()
            if label and self._a_href:
                self._md_parts.append(f'[{label}]({self._a_href})')
                self._text_parts.append(label)
            elif label:
                self._md_parts.append(label)
                self._text_parts.append(label)
            self._in_a = False
        elif t in {'td', 'th'} and self._in_cell:
            cell = re.sub(r'\s+', ' ', ''.join(self._cell_buf)).strip()
            self._cur_row.append(cell)
            self._in_cell = False
        elif t == 'tr' and self._in_table:
            if self._cur_row:
                self._cur_table.append(self._cur_row)
                self._md_parts.append('\n| ' + ' | '.join(self._cur_row) + ' |')
            self._cur_row = []
        elif t == 'table' and self._in_table:
            if self._cur_table:
                self.tables.append(self._cur_table)
                self._md_parts.append('\n')
            self._in_table = False
        elif t in {'p', 'li', 'section', 'article'}:
            self._md_parts.append('\n')
            self._text_parts.append('\n')

    def handle_data(self, data: str) -> None:
        if self.skip:
            return
        if self.in_title:
            self.title_parts.append(data)
            return
        if self._heading_level is not None:
            self._heading_buf.append(data)
        if self._in_cell:
            self._cell_buf.append(data)
        if self._in_a:
            self._a_text.append(data)
            return
        self._md_parts.append(data)
        self._text_parts.append(data)


def extract_html_structured(html_content: str | bytes, *, base_url: str = '') -> dict[str, Any]:
    """Extract clean Markdown, plain text, OpenGraph/meta, headings, tables, and media from HTML."""
    raw = html_content.decode('utf-8', 'replace') if isinstance(html_content, bytes) else str(html_content or '')
    parser = _StructuredHTMLParser(base_url=base_url)
    parser.feed(raw)
    parser.close()

    raw_title = re.sub(r'\s+', ' ', ' '.join(parser.title_parts)).strip()[:300]
    raw_text = '\n'.join(
        re.sub(r'\s+', ' ', ln).strip()
        for ln in ''.join(parser._text_parts).splitlines()
        if ln.strip()
    )
    raw_md = '\n'.join(
        re.sub(r'[ \t]+', ' ', ln).rstrip()
        for ln in ''.join(parser._md_parts).splitlines()
        if ln.strip()
    )

    title, t_hits = neutralize_prompt_injection(raw_title)
    text, txt_hits = neutralize_prompt_injection(raw_text)
    markdown, md_hits = neutralize_prompt_injection(raw_md)
    flagged = bool(t_hits or txt_hits or md_hits)

    tables_struct = []
    for tbl in parser.tables[:20]:
        if len(tbl) >= 2:
            tables_struct.append({'headers': tbl[0], 'rows': tbl[1:]})
        elif tbl:
            tables_struct.append({'headers': tbl[0], 'rows': []})

    return {
        'title': title,
        'markdown': markdown[:100_000],
        'text': text[:100_000],
        'meta': parser.meta,
        'opengraph': parser.opengraph,
        'headings': parser.headings[:100],
        'tables': tables_struct,
        'media': parser.media,
        'links': parser.links[:150],
        'sha256': hashlib.sha256(text.encode('utf-8')).hexdigest(),
        'prompt_injection_flagged': flagged,
        'untrusted_data': True,
    }


def extract_document(
    data: bytes,
    mime_type: str,
    *,
    filename: str = '',
    max_bytes: int = MAX_BYTES,
    quarantine_dir: Path | None = None,
    ocr_hook: Callable[[bytes, str], str] | None = None,
) -> dict[str, Any]:
    """
    Validate and extract text from PDF, DOCX, or image (via optional OCR hook).
    Strictly validates magic bytes & byte cap and treats all extracted output as untrusted data.
    """
    check = validate_binary_asset(
        data,
        mime_type,
        max_bytes=max_bytes,
        quarantine_dir=quarantine_dir,
        filename=filename,
    )
    kind = check['detected_type']
    raw_text = ''
    pages = 1

    if kind == 'pdf':
        try:
            from pypdf import PdfReader  # type: ignore

            reader = PdfReader(io.BytesIO(data))
            pages = len(reader.pages)
            parts = []
            for page in reader.pages[:50]:
                parts.append(page.extract_text() or '')
            raw_text = '\n'.join(parts)
        except ImportError as exc:
            raise CrawlError('pypdf not installed for PDF extraction') from exc
    elif kind == 'docx':
        try:
            from docx import Document  # type: ignore

            doc = Document(io.BytesIO(data))
            parts = [p.text for p in doc.paragraphs if p.text and p.text.strip()]
            for tbl in doc.tables[:20]:
                for row in tbl.rows:
                    cells = [c.text.strip() for c in row.cells]
                    if any(cells):
                        parts.append(' | '.join(cells))
            raw_text = '\n'.join(parts)
        except ImportError as exc:
            raise CrawlError('python-docx not installed for DOCX extraction') from exc
    elif kind in ('png', 'jpeg'):
        if ocr_hook is None:
            raise CrawlError('OCR hook not configured for image extraction')
        raw_text = ocr_hook(data, check['mime'])
    else:
        raise CrawlError(f'no text extractor for {kind}')

    clean_text, hits = neutralize_prompt_injection(raw_text)
    clean_text = re.sub(r'\n{3,}', '\n\n', clean_text).strip()[:100_000]
    return {
        'filename': filename,
        'mime': check['mime'],
        'detected_type': kind,
        'size_bytes': check['size_bytes'],
        'sha256': check['sha256'],
        'pages': pages,
        'text': clean_text,
        'prompt_injection_flagged': bool(hits),
        'untrusted_data': True,
    }
