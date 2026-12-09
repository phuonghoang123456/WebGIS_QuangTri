from datetime import date, datetime, timedelta, timezone
import json
import time
from sqlalchemy import text
from backend.extensions import db

LOCK = 81720410

def init_tables():
    db.session.execute(text('''CREATE TABLE IF NOT EXISTS research_sync_jobs (
      id BIGSERIAL PRIMARY KEY, created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
      finished_at TIMESTAMPTZ, status TEXT NOT NULL DEFAULT 'QUEUED', detail TEXT)'''))
    db.session.execute(text('''CREATE TABLE IF NOT EXISTS research_sync_months (
      period TEXT PRIMARY KEY, updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
      payload JSONB NOT NULL, status TEXT NOT NULL)'''))
    db.session.commit()

def enqueue():
    db.session.execute(text('SELECT pg_advisory_xact_lock(:k)'), {'k':LOCK+1})
    row=db.session.execute(text("SELECT id FROM research_sync_jobs WHERE status IN ('QUEUED','RUNNING') ORDER BY id LIMIT 1")).scalar()
    if row is None:
        row=db.session.execute(text('INSERT INTO research_sync_jobs DEFAULT VALUES RETURNING id')).scalar()
    db.session.commit()
    return row

def snapshot():
    jobs=db.session.execute(text('SELECT * FROM research_sync_jobs ORDER BY id DESC LIMIT 30')).mappings().all()
    months=db.session.execute(text('SELECT * FROM research_sync_months ORDER BY period DESC LIMIT 120')).mappings().all()
    return {'jobs':[dict(r) for r in jobs], 'months':[dict(r) for r in months]}

def process_months():
    from backend.services.gee_service import initialize_gee
    from backend.services.sync_climate_timeseries_service import get_yearly_monthly_climate
    from backend.services.sync_modis_timeseries_service import get_yearly_monthly_modis
    from backend.services.sync_data_harmonization_service import get_harmonization_statistics,get_month_period
    from backend.services.sync_tvdi_timeseries_service import load_references,calculate_monthly_reference_tvdi
    initialize_gee()
    refs=load_references()
    # Only closed months; retry incomplete months and refresh the last three closed months.
    today=datetime.now(timezone(timedelta(hours=7))).date()
    cutoff=today.replace(day=1)
    recent=(cutoff-timedelta(days=92)).strftime('%Y-%m')
    existing=dict(db.session.execute(text('SELECT period,status FROM research_sync_months')).all())
    count=0
    for year in range(2026,cutoff.year+1):
        months=[m for m in range(1,13) if date(year,m,1)<cutoff and (existing.get(f'{year}-{m:02d}')!='PROCESSED' or f'{year}-{m:02d}'>=recent)]
        if not months: continue
        climate={int(r['month']):r for r in get_yearly_monthly_climate(year)}
        modis={int(r['month']):r for r in get_yearly_monthly_modis(year)}
        for m in months:
            c, v=climate[m],modis[m]
            start,end=get_month_period(year,m)
            quality=None; tvdi=None
            if v.get('ndvi_image_count',0) and v.get('lst_image_count',0):
                quality=get_harmonization_statistics(start,end)
                coverage=quality.get('joint_valid_area_percent')
                if coverage is not None and coverage>=50:
                    tvdi=calculate_monthly_reference_tvdi(year,m,coverage,refs[m])
            # A processed month can still have low spatial coverage; retain explicit quality flags.
            status='PROCESSED' if c.get('status')=='SUCCESS' and v.get('ndvi_status') not in (None,'NO_DATA') and v.get('lst_status') not in (None,'NO_DATA') else 'WAITING_DATA'
            payload={'climate':c,'modis':v,'quality':quality,'tvdi':tvdi,'tvdi_note': 'Chỉ tính khi độ bao phủ chung đạt 50% và có cạnh tham chiếu hợp lệ.'}
            db.session.execute(text('''INSERT INTO research_sync_months(period,payload,status) VALUES (:p,CAST(:j AS jsonb),:s)
            ON CONFLICT(period) DO UPDATE SET payload=excluded.payload,status=excluded.status,updated_at=now()'''),{'p':f'{year}-{m:02d}','j':json.dumps(payload,ensure_ascii=False,allow_nan=False),'s':status})
            db.session.commit(); count+=1
    return count

def worker_tick():
    # Dedicated connection holds a session-level lock across commits and GEE calls.
    with db.engine.connect() as conn:
        if not conn.execute(text('SELECT pg_try_advisory_lock(:k)'),{'k':LOCK}).scalar(): return
        conn.commit()
        try:
            db.session.execute(text("UPDATE research_sync_jobs SET status='FAILED',finished_at=now(),detail='Worker bị gián đoạn' WHERE status='RUNNING'"))
            db.session.commit()
            due=db.session.execute(text("SELECT NOT EXISTS(SELECT 1 FROM research_sync_jobs WHERE created_at > now()-interval '24 hours')")).scalar()
            if due: enqueue()
            job=db.session.execute(text("SELECT id FROM research_sync_jobs WHERE status='QUEUED' ORDER BY id LIMIT 1")).scalar()
            if job is None: return
            db.session.execute(text("UPDATE research_sync_jobs SET status='RUNNING' WHERE id=:id"),{'id':job}); db.session.commit()
            for attempt in range(3):
                try:
                    n=process_months(); status='SUCCESS'; detail=f'Đã xử lý {n} tháng; xem trạng thái chất lượng từng tháng.'; break
                except Exception as exc:
                    db.session.rollback(); status='FAILED'; detail=f'Lỗi xử lý: {type(exc).__name__}'
                    if attempt<2: time.sleep(30*(attempt+1))
            db.session.execute(text('UPDATE research_sync_jobs SET status=:s,detail=:d,finished_at=now() WHERE id=:id'),{'s':status,'d':detail,'id':job}); db.session.commit()
        finally:
            db.session.rollback(); conn.execute(text('SELECT pg_advisory_unlock(:k)'),{'k':LOCK}); conn.commit()
