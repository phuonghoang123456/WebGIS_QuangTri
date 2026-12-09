from pathlib import Path
import ast
root=Path(__file__).resolve().parents[2]
changes=[]
def patch(name, replacements):
    p=root/name; s=p.read_text(encoding='utf-8-sig')
    for old,new in replacements:
        if new in s: continue
        if s.count(old)!=1: raise RuntimeError(f'Không tìm thấy vị trí duy nhất: {name}: {old}')
        s=s.replace(old,new,1)
    if p.suffix=='.py': ast.parse(s)
    changes.append((p,s))
patch('backend/app.py', [('from backend.routes.admin_routes import admin_bp','from backend.routes.admin_routes import admin_bp\nfrom backend.routes.sync_routes import sync_bp'),('app.register_blueprint(admin_bp)','app.register_blueprint(admin_bp)\n    app.register_blueprint(sync_bp)')])
patch('frontend/src/App.jsx',[('import AdminDashboard from "./pages/admin/AdminDashboard";','import AdminDashboard from "./pages/admin/AdminDashboard";\nimport AdminSync from "./pages/admin/AdminSync";'),('const adminNav = [','const adminNav = [\n  { path: "/admin/sync", label: "Đồng bộ dữ liệu", icon: Activity },'),('path="/admin/exports"\n            element={<AdminExports />}\n          />','path="/admin/exports"\n            element={<AdminExports />}\n          />\n          <Route path="/admin/sync" element={<AdminSync />} />')])
for p,s in changes: p.write_text(s,encoding='utf-8')
print('STAGE10_PATCH: SUCCESS')
