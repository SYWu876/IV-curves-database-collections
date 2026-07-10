from __future__ import annotations
import re

def classify_material(text: str, materials: list[str]) -> str:
    hits=[]
    for m in materials:
        if re.search(r'(?<![A-Za-z0-9])'+re.escape(m)+r'(?![A-Za-z0-9])', text, re.I): hits.append(m)
    return '; '.join(dict.fromkeys(hits))

def score_record(rec: dict, cfg: dict) -> float:
    text = f"{rec.get('title','')} {rec.get('abstract','')}".lower()
    score=0.0
    score += 4 * sum(1 for x in cfg['include_terms'] if x.lower() in text)
    score += 5 * sum(1 for x in cfg['materials'] if x.lower() in text)
    score -= 8 * sum(1 for x in cfg['exclude_terms'] if x.lower() in text)
    score += 3 if rec.get('is_oa') is True else 0
    score += 2 if rec.get('pdf_url') else 0
    score += min(float(rec.get('cited_by_count') or 0) / 50.0, 4)
    year = rec.get('year') or 0
    if cfg.get('from_year',0) <= year <= cfg.get('to_year',9999): score += 1
    return round(score,3)
