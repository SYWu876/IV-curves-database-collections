import sys
from pathlib import Path
import pandas as pd
sys.path.insert(0,str(Path(__file__).parents[1]/'src'))
from ivlit.extract import identify_columns, extract_iv

def test_identify_columns():
    df=pd.DataFrame({'Vds (V)':[0,1], 'Ids (A)':[0,1e-6], 'Vg (V)':[10,10]})
    v,i,g,rc=identify_columns(df)
    assert 'Vds (V)' in v and 'Ids (A)' in i and 'Vg (V)' in g
