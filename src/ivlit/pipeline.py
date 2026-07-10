from __future__ import annotations
import argparse, json
from pathlib import Path
import pandas as pd, yaml
from tqdm import tqdm
from .search import search_openalex, search_crossref, enrich_unpaywall
from .rank import score_record, classify_material
from .utils import normalize_doi, safe_name, PoliteSession
from .download import discover_links, download_file
from .extract import extract_iv
from .export import write_outputs

def dedupe(rows):
    best={}
    for r in rows:
        key=normalize_doi(r.get('doi')) or (r.get('title','').lower().strip())
        if not key: continue
        if key not in best: best[key]=r
        else:
            for k,v in r.items():
                if not best[key].get(k) and v: best[key][k]=v
            best[key]['source_api']=','.join(sorted(set((best[key].get('source_api','')+','+r.get('source_api','')).strip(',').split(','))))
    return list(best.values())

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--settings',default='config/settings.yml')
    ap.add_argument('--search-config',default='config/search_queries.yml')
    ap.add_argument('--stage',choices=['search','download','extract','all'],default='all')
    ap.add_argument('--limit',type=int,default=250)
    args=ap.parse_args()
    settings=yaml.safe_load(Path(args.settings).read_text())
    cfg=yaml.safe_load(Path(args.search_config).read_text())
    out=Path(settings.get('output_dir','outputs')); out.mkdir(exist_ok=True)
    session=PoliteSession(settings['user_agent'],settings.get('request_delay_seconds',1.0))
    papers_path=out/'processed'/'papers.csv'; files_path=out/'processed'/'files.csv'
    if args.stage in {'search','all'}:
        rows=[]
        for q in tqdm(cfg['queries'],desc='Searching'):
            rows += search_openalex(q,settings['contact_email'],settings.get('openalex_api_key',''),pages=2)
            rows += search_crossref(q,settings.get('crossref_mailto',settings['contact_email']),rows=100)
        rows=dedupe(rows)
        for r in rows:
            r['material']=classify_material(r.get('title',''),cfg['materials'])
            r['relevance_score']=score_record(r,cfg)
        rows=sorted(rows,key=lambda x:x['relevance_score'],reverse=True)[:args.limit*2]
        rows=list(tqdm(enrich_unpaywall(rows,settings['contact_email'],session),total=len(rows),desc='OA enrichment'))
        rows=sorted(rows,key=lambda x:score_record(x,cfg),reverse=True)[:args.limit]
        for n,r in enumerate(rows,1): r['paper_id']=f'P{n:04d}'
        pd.DataFrame(rows).to_csv(papers_path,index=False)
    papers=pd.read_csv(papers_path).fillna('')
    file_rows=[]
    if args.stage in {'download','all'}:
        for rec in tqdm(papers.to_dict('records'),desc='Supplements'):
            links=[]
            if settings.get('allow_landing_page_supplement_scan',True) and rec.get('landing_url'):
                try: links=discover_links(rec['landing_url'],session)
                except Exception as e:
                    file_rows.append({'paper_id':rec['paper_id'],'status':'landing_error','error':str(e),'source_url':rec['landing_url']})
            if settings.get('allow_article_pdf_download',True) and rec.get('pdf_url'):
                links.append({'url':rec['pdf_url'],'label':'open article PDF','source_page':rec.get('landing_url','')})
            if not links:
                file_rows.append({'paper_id':rec['paper_id'],'status':'no_open_file_found','source_url':rec.get('landing_url','')})
            for idx,link in enumerate(links[:12],1):
                try:
                    d=download_file(link['url'],out/'raw'/rec['paper_id'],session,settings.get('max_download_mb',100))
                    file_rows.append({'paper_id':rec['paper_id'],'status':'downloaded','label':link.get('label',''),
                                      'source_url':link['url'],**d})
                except Exception as e:
                    file_rows.append({'paper_id':rec['paper_id'],'status':'download_error','label':link.get('label',''),
                                      'source_url':link['url'],'error':str(e)})
        pd.DataFrame(file_rows).to_csv(files_path,index=False)
    files=pd.read_csv(files_path).fillna('') if files_path.exists() else pd.DataFrame()
    all_iv=[]; all_inv=[]; review=[]
    if args.stage in {'extract','all'}:
        for fr in tqdm(files.to_dict('records'),desc='Extracting'):
            if fr.get('status')!='downloaded' or not fr.get('local_path'): continue
            p=Path(fr['local_path'])
            try:
                iv,inv=extract_iv(p,fr['paper_id'],fr.get('source_url',''))
                if not iv.empty: all_iv.append(iv)
                if not inv.empty: all_inv.append(inv)
                if inv.empty or not inv['auto_extractable'].any():
                    review.append({'paper_id':fr['paper_id'],'reason':'No tabular I-V pair detected; inspect figures/tables manually',
                                   'local_path':str(p),'source_url':fr.get('source_url',''),'priority':'medium'})
            except Exception as e:
                review.append({'paper_id':fr['paper_id'],'reason':'Extraction error: '+str(e),'local_path':str(p),
                               'source_url':fr.get('source_url',''),'priority':'high'})
        iv=pd.concat(all_iv,ignore_index=True) if all_iv else pd.DataFrame()
        inv=pd.concat(all_inv,ignore_index=True) if all_inv else pd.DataFrame()
        review_df=pd.DataFrame(review)
        write_outputs(papers,files,iv,inv,review_df,out/'processed')
    print(f'Completed. Outputs: {out / "processed"}')
if __name__=='__main__': main()
