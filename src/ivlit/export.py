from __future__ import annotations
from pathlib import Path
import pandas as pd

def write_outputs(papers, files, iv, inventory, review, outdir: Path):
    outdir.mkdir(parents=True,exist_ok=True)
    frames={'papers':papers,'files':files,'iv_curves':iv,'data_inventory':inventory,'review_queue':review}
    for name,df in frames.items():
        df.to_csv(outdir/f'{name}.csv',index=False)
    # Convenience workbook. CSV files remain the canonical outputs.
    with pd.ExcelWriter(outdir/'2D_IV_database.xlsx',engine='openpyxl') as xw:
        for name,df in frames.items():
            df.to_excel(xw,sheet_name=name[:31],index=False)
