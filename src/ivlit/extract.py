from __future__ import annotations
import json, re, zipfile
from pathlib import Path
import numpy as np
import pandas as pd

VOLT_RE=re.compile(r'(^|[^a-z])(v|voltage|vds|vd|v_d|drain.?voltage|bias)([^a-z]|$)',re.I)
CURR_RE=re.compile(r'(^|[^a-z])(i|current|ids|id|i_d|drain.?current)([^a-z]|$)',re.I)
GATE_RE=re.compile(r'(vg|vgs|gate.?voltage)',re.I)
RC_RE=re.compile(r'(contact.?resistance|\brc\b|r_c)',re.I)

def unpack(path: Path, out_dir: Path):
    if path.suffix.lower()=='.zip':
        out_dir.mkdir(parents=True,exist_ok=True)
        with zipfile.ZipFile(path) as z:
            safe=[]
            for n in z.namelist():
                target=(out_dir/n).resolve()
                if str(target).startswith(str(out_dir.resolve())): safe.append(n)
            z.extractall(out_dir,members=safe)
        return [p for p in out_dir.rglob('*') if p.is_file()]
    return [path]

def read_tables(path: Path):
    ext=path.suffix.lower(); tables=[]
    try:
        if ext in {'.xlsx','.xls'}:
            book=pd.ExcelFile(path)
            for s in book.sheet_names:
                tables.append((s,pd.read_excel(path,sheet_name=s)))
        elif ext=='.csv': tables.append(('data',pd.read_csv(path,sep=None,engine='python')))
        elif ext in {'.tsv','.txt','.dat'}:
            tables.append(('data',pd.read_csv(path,sep=None,engine='python',comment='#')))
        elif ext=='.json':
            obj=json.loads(path.read_text(errors='ignore'))
            if isinstance(obj,list): tables.append(('data',pd.DataFrame(obj)))
    except Exception:
        pass
    return tables

def identify_columns(df: pd.DataFrame):
    cols=[str(c).strip() for c in df.columns]
    voltage=[c for c in cols if VOLT_RE.search(c) and not GATE_RE.search(c)]
    current=[c for c in cols if CURR_RE.search(c)]
    gate=[c for c in cols if GATE_RE.search(c)]
    rc=[c for c in cols if RC_RE.search(c)]
    return voltage,current,gate,rc

def extract_iv(path: Path, paper_id: str, source_url: str=''):
    curves=[]; inventory=[]
    files=unpack(path,path.parent/(path.stem+'_unpacked'))
    for f in files:
        for sheet,df in read_tables(f):
            if df.empty: continue
            df.columns=[str(c).strip() for c in df.columns]
            vcols,icols,gcols,rccols=identify_columns(df)
            inventory.append({'paper_id':paper_id,'file':str(f),'sheet':sheet,'rows':len(df),
                              'columns':' | '.join(df.columns),'voltage_columns':' | '.join(vcols),
                              'current_columns':' | '.join(icols),'gate_columns':' | '.join(gcols),
                              'rc_columns':' | '.join(rccols),'source_url':source_url,
                              'auto_extractable':bool(vcols and icols)})
            for v in vcols:
                for i in icols:
                    temp=pd.DataFrame({'voltage':pd.to_numeric(df[v],errors='coerce'),
                                       'current':pd.to_numeric(df[i],errors='coerce')}).dropna()
                    if len(temp)<5: continue
                    temp=temp[np.isfinite(temp.voltage)&np.isfinite(temp.current)]
                    if len(temp)<5: continue
                    temp['paper_id']=paper_id; temp['source_file']=str(f); temp['source_sheet']=sheet
                    temp['voltage_column']=v; temp['current_column']=i; temp['source_url']=source_url
                    curves.append(temp)
    return (pd.concat(curves,ignore_index=True) if curves else pd.DataFrame(), pd.DataFrame(inventory))
