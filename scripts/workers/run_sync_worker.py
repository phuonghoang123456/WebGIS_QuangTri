import argparse,time
from backend.app import create_app
from backend.services.sync_service import init_tables,worker_tick
p=argparse.ArgumentParser(); p.add_argument('--init',action='store_true'); p.add_argument('--once',action='store_true'); args=p.parse_args()
app=create_app()
with app.app_context():
    init_tables()
    if not args.init:
        while True:
            worker_tick()
            if args.once: break
            time.sleep(30)
