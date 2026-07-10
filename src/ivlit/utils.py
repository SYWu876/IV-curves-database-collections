from __future__ import annotations
import hashlib, re, time
from pathlib import Path
from urllib.parse import urlparse
import requests
from tenacity import retry, stop_after_attempt, wait_exponential

DOI_RE = re.compile(r'10\.\d{4,9}/[-._;()/:A-Z0-9]+', re.I)


def normalize_doi(value: str | None) -> str:
    if not value:
        return ''
    value = value.strip()
    value = re.sub(r'^https?://(dx\.)?doi\.org/', '', value, flags=re.I)
    value = re.sub(r'^doi:\s*', '', value, flags=re.I)
    m = DOI_RE.search(value)
    return m.group(0).rstrip('.,;)').lower() if m else value.lower()


def safe_name(value: str, max_len: int = 140) -> str:
    value = re.sub(r'[^A-Za-z0-9._-]+', '_', value).strip('_')
    return value[:max_len] or 'file'


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()

class PoliteSession:
    def __init__(self, user_agent: str, delay: float = 1.0):
        self.s = requests.Session()
        self.s.headers.update({'User-Agent': user_agent, 'Accept': '*/*'})
        self.delay = delay
        self._last = 0.0

    @retry(stop=stop_after_attempt(4), wait=wait_exponential(min=1, max=20))
    def get(self, url: str, **kwargs) -> requests.Response:
        elapsed = time.time() - self._last
        if elapsed < self.delay:
            time.sleep(self.delay - elapsed)
        r = self.s.get(url, timeout=45, allow_redirects=True, **kwargs)
        self._last = time.time()
        r.raise_for_status()
        return r


def domain(url: str) -> str:
    return urlparse(url).netloc.lower()
