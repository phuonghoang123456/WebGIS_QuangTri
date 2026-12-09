from pathlib import Path
import json
import pandas as pd
import numpy as np
from scipy.stats import pearsonr, spearmanr

ROOT = Path(__file__).resolve().parents[2]
MONTHLY = ROOT / 'data/trends/monthly/monthly_timeseries_complete_2010_2025.csv'
AREA = ROOT / 'data/trends/tvdi/tvdi_timeseries_2010_2025.csv'
COLS = {'temperature':'temperature_c_analysis','rainfall':'rainfall_mm_analysis','soil_moisture':'soil_moisture_analysis','ndvi':'ndvi_mean_analysis','lst':'lst_mean_analysis','tvdi':'tvdi_mean_analysis'}

def read(path):
    d = pd.read_csv(path).sort_values(['year','month'])
    if len(d)!=192 or d.duplicated(['year','month']).any() or set(zip(d.year,d.month)) != {(y,m) for y in range(2010,2026) for m in range(1,13)}:
        raise ValueError('Invalid monthly grid')
    return d

def records(d):
    return json.loads(d.to_json(orient='records',double_precision=12))

def correlations():
    d=read(MONTHLY); out=[]
    for name,col in COLS.items():
        if name=='tvdi': continue
        for mode in ['raw','monthly_anomaly']:
            x=d[[col,COLS['tvdi'],'month']].dropna().copy()
            if mode=='monthly_anomaly':
                x=x[x.groupby('month')[col].transform('size')>=3].copy()
                for c in [col,COLS['tvdi']]: x[c]=x[c]-x.groupby('month')[c].transform('mean')
            for method,fn in [('Pearson',pearsonr),('Spearman',spearmanr)]:
                r={'indicator':name,'mode':mode,'method':method,'n':len(x),'r':None,'p':None,'q':None,'status':'INSUFFICIENT_DATA'}
                if len(x)>=8 and x[col].nunique()>1 and x[COLS['tvdi']].nunique()>1:
                    a,b=fn(x[col],x[COLS['tvdi']]); r.update(r=float(a),p=float(b),status='EXPLORATORY')
                out.append(r)
    valid=sorted([r for r in out if r['p'] is not None],key=lambda r:r['p']); q=1.
    for i in range(len(valid)-1,-1,-1):
        q=min(q,valid[i]['p']*len(valid)/(i+1)); valid[i]['q']=q
    return out

def areas():
    d=read(AREA); return records(d[['year','month','period','status','tvdi_coverage_percent','tvdi_valid_area_km2','tvdi_missing_area_km2','total_area_km2','severe_drought_percent_total']+[f'class_{i}_area_km2' for i in range(1,6)]])

def events():
    d=read(AREA); out=[]; run=[]
    def flush():
        if len(run)>=2: out.append({'start':run[0]['period'],'end':run[-1]['period'],'months':len(run),'peak_percent_total':max(r['severe_drought_percent_total'] for r in run),'status':'CANDIDATE_NOT_VALIDATED'})
        run.clear()
    for r in records(d):
        if r['status']=='SUCCESS' and r['severe_drought_percent_total'] is not None and r['severe_drought_percent_total']>=30: run.append(r)
        else: flush()
    flush(); return out

def validation():
    return {'status':'EXTERNAL_VALIDATION_PENDING','proxy': [r for r in correlations() if r['indicator']=='soil_moisture'],'note':'Soil moisture is a proxy, not TVDI ground truth. No MAE/RMSE across incompatible units. Independent station/event evidence required.'}

def spatial_change(a,b):
    from backend.services.tvdi_timeseries_service import load_references
    from backend.services.data_harmonization_service import build_harmonized_image,get_month_period
    from backend.services.tvdi_calculation_service import build_tvdi_image
    from backend.services.gee_service import initialize_gee,get_quangtri_geometry
    import ee
    d=read(AREA).set_index('period'); refs=load_references()
    if a not in d.index or b not in d.index or a==b: raise ValueError('Choose two different YYYY-MM periods')
    if a[-2:]!=b[-2:]: raise ValueError('Choose the same calendar month for comparable reference edges')
    if any(d.loc[p,'status']!='SUCCESS' for p in [a,b]): raise ValueError('Both periods must pass quality control')
    initialize_gee()
    def image(p):
        y,m=map(int,p.split('-')); start,end=get_month_period(y,m)
        return build_tvdi_image(build_harmonized_image(start,end),refs[m]['regression']).select('TVDI')
    delta=image(b).subtract(image(a)).rename('delta'); geom=get_quangtri_geometry(); proj=delta.projection()
    area=ee.Image.pixelArea().updateMask(delta.mask()).reduceRegion(ee.Reducer.sum(),geom,crs=proj,maxPixels=1e8).get('area').getInfo()
    total=geom.area(maxError=100).getInfo(); coverage=100*(area or 0)/total
    if coverage<50: return {'status':'LOW_COMMON_COVERAGE','coverage_percent':coverage,'tile_url':None}
    tile=delta.getMapId({'min':-1,'max':1,'palette':['2166ac','ffffff','b2182b']})['tile_fetcher'].url_format
    return {'status':'SUCCESS','coverage_percent':coverage,'tile_url':tile,'start':a,'end':b}
