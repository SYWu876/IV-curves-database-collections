from __future__ import annotations
import mimetypes, re
from pathlib import Path
from urllib.parse import urljoin, urlparse
from bs4 import BeautifulSoup
from .utils import safe_name, sha256_file, PoliteSession

SUPP_PAT = re.compile(r'(supplement|supporting|source.?data|dataset|additional.?file|esm|electronic.?supp)', re.I)
DATA_EXT = {'.csv','.tsv','.txt','.dat','.xlsx','.xls','.zip','.tar','.gz','.json','.xml','.pdf'}

def discover_links(landing_url: str, session: PoliteSession):
    if not landing_url: return []
    r = session.get(landing_url, headers={'Accept':'text/html,application/xhtml+xml'})
    if 'html' not in r.headers.get('content-type','').lower(): return []
    soup = BeautifulSoup(r.text,'lxml')
    found=[]
    for a in soup.select('a[href]'):
        href=urljoin(r.url,a.get('href',''))
        label=' '.join(a.get_text(' ',strip=True).split())
        ext=Path(urlparse(href).path).suffix.lower()
        if SUPP_PAT.search(label+' '+href) or ext in DATA_EXT:
            found.append({'url':href,'label':label,'source_page':r.url})
    uniq={x['url']:x for x in found}
    return list(uniq.values())

def download_file(url: str, dest_dir: Path, session: PoliteSession, max_mb: int=100):
    r=session.get(url, stream=True)
    length=int(r.headers.get('content-length') or 0)
    if length > max_mb*1024*1024: raise ValueError('file exceeds size limit')
    cd=r.headers.get('content-disposition','')
    m=re.search(r'filename\*?=(?:UTF-8\'\')?["\']?([^"\';]+)',cd,re.I)
    name=m.group(1) if m else Path(urlparse(r.url).path).name
    if not name or '.' not in name:
        ext=mimetypes.guess_extension(r.headers.get('content-type','').split(';')[0]) or '.bin'
        name='download'+ext
    path=dest_dir/safe_name(name)
    dest_dir.mkdir(parents=True,exist_ok=True)
    total=0
    with path.open('wb') as f:
        for chunk in r.iter_content(1024*128):
            if not chunk: continue
            total+=len(chunk)
            if total > max_mb*1024*1024:
                f.close(); path.unlink(missing_ok=True); raise ValueError('stream exceeded size limit')
            f.write(chunk)
    return {'local_path':str(path),'bytes':total,'sha256':sha256_file(path),
            'content_type':r.headers.get('content-type',''),'final_url':r.url}
