"""Exploratory analyses on quality-screened historical monthly records."""
from pathlib import Path
import pandas as pd
import numpy as np
from scipy.stats import pearsonr, spearmanr
ROOT=Path(__file__).resolve().parents[2]/'data/trends'

def load(root=ROOT):
    d=pd.read_csv(root/'monthly/monthly_timeseries_complete_2010_2025.csv').sort_values('period')
    a=pd.read_csv(root/'tvdi/tvdi_timeseries_2010_2025.csv').sort_values('period')
    expected=pd.period_range('2010-01','2025-12',freq='M').astype(str).tolist()
    for frame in (d,a):
        if frame.period.tolist()!=expected: raise ValueError('Invalid monthly grid')
    return d,a

def lagged(d):
    out=[]
    for col in ['temperature_c','rainfall_mm','soil_moisture','ndvi_mean','lst_mean']:
        for mode in ['raw','anomaly']:
            x=d[col+'_analysis'].copy(); y=d.tvdi_mean_analysis.copy()
            if mode=='anomaly':
                x=x-x.groupby(d.month).transform('mean'); y=y-y.groupby(d.month).transform('mean')
            for lag in range(4):
                pair=pd.concat([x.shift(lag),y],axis=1).dropna()
                for method,fn in [('Pearson',pearsonr),('Spearman',spearmanr)]:
                    r=dict(indicator=col,mode=mode,lag_months=lag,method=method,n=len(pair),r=None,p=None,q=None,status='INSUFFICIENT_DATA')
                    if len(pair)>=8 and pair.iloc[:,0].nunique()>1 and pair.iloc[:,1].nunique()>1:
                        v,p=fn(pair.iloc[:,0],pair.iloc[:,1]);r.update(r=float(v),p=float(p),status='EXPLORATORY')
                    out.append(r)
    valid=sorted([r for r in out if r['p'] is not None],key=lambda r:r['p']); q=1.
    for i in range(len(valid)-1,-1,-1):
        q=min(q,valid[i]['p']*len(valid)/(i+1));valid[i]['q']=q
    return out

def sensitivity(a):
    out=[]
    for threshold in [10,20,30,40,50]:
        for duration in [1,2,3]:
            run=[];events=[]
            for row in a.itertuples():
                if row.status=='SUCCESS' and row.severe_drought_percent_total>=threshold: run.append(row.period)
                else:
                    if len(run)>=duration: events.append(run)
                    run=[]
            if len(run)>=duration: events.append(run)
            out.append(dict(area_threshold_percent=threshold,duration_months=duration,event_count=len(events),event_periods='; '.join(f'{r[0]} – {r[-1]}' for r in events),status='EXPLORATORY'))
    return out

def quality(d):
    out=[]
    for col in ['temperature_c','rainfall_mm','soil_moisture','ndvi_mean','lst_mean','tvdi_mean']:
        for year,g in d.groupby('year'):
            n=int(g[col+'_analysis'].notna().sum());out.append(dict(indicator=col,year=int(year),valid_months=n,missing_months=12-n,coverage_percent=100*n/12))
    return out

def results(kind,root=ROOT):
    d,a=load(root)
    return {'lagged':lambda:lagged(d),'sensitivity':lambda:sensitivity(a),'yearly_quality':lambda:quality(d)}[kind]()
