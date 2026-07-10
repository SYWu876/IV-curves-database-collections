from __future__ import annotations
from typing import Iterable
import requests
from .utils import normalize_doi, PoliteSession


def search_openalex(query: str, email: str, api_key: str = '', per_page: int = 100, pages: int = 2):
    cursor = '*'
    out = []
    for _ in range(pages):
        params = {'search': query, 'per-page': per_page, 'cursor': cursor, 'mailto': email,
                  'filter': 'type:article|preprint'}
        if api_key:
            params['api_key'] = api_key
        r = requests.get('https://api.openalex.org/works', params=params, timeout=60)
        r.raise_for_status()
        payload = r.json()
        for w in payload.get('results', []):
            doi = normalize_doi(w.get('doi'))
            authors = '; '.join(a.get('author', {}).get('display_name', '') for a in w.get('authorships', []))
            loc = w.get('primary_location') or {}
            src = loc.get('source') or {}
            oa = w.get('open_access') or {}
            best = w.get('best_oa_location') or {}
            out.append({
                'doi': doi, 'title': w.get('title',''), 'year': w.get('publication_year'),
                'publication_date': w.get('publication_date',''), 'authors': authors,
                'journal': src.get('display_name',''), 'publisher': src.get('host_organization_name',''),
                'cited_by_count': w.get('cited_by_count',0), 'openalex_id': w.get('id',''),
                'is_oa': oa.get('is_oa',False), 'oa_status': oa.get('oa_status',''),
                'landing_url': loc.get('landing_page_url','') or best.get('landing_page_url',''),
                'pdf_url': best.get('pdf_url','') or loc.get('pdf_url',''),
                'source_api': 'OpenAlex', 'search_query': query,
            })
        cursor = payload.get('meta', {}).get('next_cursor')
        if not cursor:
            break
    return out


def search_crossref(query: str, mailto: str, rows: int = 200):
    params = {'query.bibliographic': query, 'rows': rows, 'mailto': mailto,
              'select': 'DOI,title,author,published,container-title,publisher,URL,type,license,link,is-referenced-by-count'}
    r = requests.get('https://api.crossref.org/works', params=params, timeout=60,
                     headers={'User-Agent': f'NDHU-2D-IV-DB/0.1 (mailto:{mailto})'})
    r.raise_for_status()
    out=[]
    for w in r.json().get('message',{}).get('items',[]):
        title = (w.get('title') or [''])[0]
        authors = '; '.join(' '.join(filter(None,[a.get('given',''),a.get('family','')])) for a in w.get('author',[]))
        parts = ((w.get('published') or {}).get('date-parts') or [[]])[0]
        year = parts[0] if parts else None
        links = w.get('link') or []
        pdf = next((x.get('URL','') for x in links if 'pdf' in x.get('content-type','').lower()), '')
        out.append({'doi':normalize_doi(w.get('DOI')),'title':title,'year':year,'publication_date':'',
                    'authors':authors,'journal':(w.get('container-title') or [''])[0],
                    'publisher':w.get('publisher',''),'cited_by_count':w.get('is-referenced-by-count',0),
                    'openalex_id':'','is_oa':'','oa_status':'','landing_url':w.get('URL',''),'pdf_url':pdf,
                    'source_api':'Crossref','search_query':query})
    return out


def enrich_unpaywall(records: Iterable[dict], email: str, session: PoliteSession):
    for rec in records:
        doi = rec.get('doi','')
        if not doi:
            yield rec; continue
        try:
            data = session.get(f'https://api.unpaywall.org/v2/{doi}', params={'email':email}).json()
            best = data.get('best_oa_location') or {}
            rec['is_oa'] = data.get('is_oa', rec.get('is_oa',''))
            rec['oa_status'] = data.get('oa_status', rec.get('oa_status',''))
            rec['landing_url'] = rec.get('landing_url') or best.get('url_for_landing_page','')
            rec['pdf_url'] = rec.get('pdf_url') or best.get('url_for_pdf','')
            rec['license'] = best.get('license','')
            rec['repository_or_publisher'] = best.get('host_type','')
        except Exception as e:
            rec['unpaywall_error'] = str(e)
        yield rec
