# WebGIS Quảng Trị – Phân tích biến động khí hậu và giám sát khô hạn

Đồ án tốt nghiệp ngành Công nghệ thông tin.

- **Sinh viên:** Hoàng Quang Phương – 1150080112
- **Giảng viên hướng dẫn:** ThS. Từ Thanh Trí
- **Repository:** https://github.com/phuonghoang123456/WebGIS_QuangTri

## 1. Giới thiệu

Hệ thống WebGIS hỗ trợ khai thác dữ liệu khí hậu và viễn thám, phân tích biến động theo thời gian, giám sát khô hạn và trực quan hóa kết quả trên bản đồ trực tuyến. Backend sử dụng Google Earth Engine (GEE) để xử lý dữ liệu; Frontend cung cấp bản đồ, biểu đồ, bảng thống kê và chức năng so sánh hai giai đoạn. Gemini hỗ trợ diễn giải kết quả đã tính toán, không thay thế kiểm định khoa học.

- **AOI:** ranh giới tỉnh Quảng Trị trước sáp nhập năm 2025.
- **Nghiên cứu lịch sử:** 2010–2025 (192 tháng cần đánh giá, không đồng nghĩa tất cả đều có dữ liệu hợp lệ).
- **Đồng bộ vận hành:** từ năm 2026, lưu riêng với kết quả nghiên cứu lịch sử.

## 2. Công nghệ

| Thành phần | Công nghệ |
|---|---|
| Frontend | React 18, Vite 6, React Router, Axios |
| Bản đồ | Leaflet, React-Leaflet, OpenStreetMap |
| Biểu đồ | Recharts |
| Backend | Python 3.12, Flask, SQLAlchemy, psycopg |
| Cơ sở dữ liệu | PostgreSQL 17, PostGIS |
| Xử lý địa không gian | Google Earth Engine Python API |
| Xác thực | JWT, Google OAuth, OTP email |
| Email | Gmail SMTP, Mail Worker |
| Nhận xét tự động | Gemini API |
| Đồng bộ | Sync Worker, hàng đợi PostgreSQL |

Phiên bản phụ thuộc cụ thể được quản lý trong `backend/requirements.txt` và `frontend/package.json`, `package-lock.json`.

## 3. Nguồn dữ liệu và phương pháp nghiên cứu

| Nguồn | Chỉ tiêu | Độ phân giải danh nghĩa |
|---|---|---|
| CHIRPS Daily | Lượng mưa | 0,05°; ngày |
| MODIS MOD13Q1 | NDVI | 250 m; 16 ngày |
| MODIS MOD11A2 | LST | 1 km; 8 ngày |
| ERA5-Land | Nhiệt độ không khí, độ ẩm đất | khoảng 9–11 km tùy lưới; tổng hợp theo tháng |

Quy trình nghiên cứu:

1. Lọc dữ liệu theo AOI và thời gian; kiểm tra chất lượng ảnh và tổng hợp theo tháng.
2. Đồng nhất NDVI về lưới LST; đánh giá độ bao phủ pixel hợp lệ. Ngưỡng bao phủ chung sử dụng trong nghiên cứu TVDI là 50%.
3. Ước lượng cạnh ướt và cạnh khô từ quan hệ NDVI–LST bằng hồi quy, cấu hình cơ sở 20 khoảng NDVI và phân vị P5/P95; đánh giá độ nhạy tham số và độ phân giải.
4. Tính TVDI = (LST − LSTwet)/(LSTdry − LSTwet), kiểm tra miền hợp lệ, giới hạn kết quả trong [0,1] và phân loại năm mức khô hạn.
5. Xây dựng chuỗi TVDI theo tháng với cạnh tham chiếu tháng lịch; ghi nhận các tháng thiếu dữ liệu hoặc thiếu cạnh tham chiếu.
6. Phân tích xu thế Mann–Kendall, Sen’s Slope, hiệu chỉnh đa kiểm định BH-FDR; phân tích tương quan Pearson/Spearman, tương quan trễ, diện tích và biến động không gian.
7. Phát hiện đợt hạn ứng viên theo cấu hình sơ bộ TVDI ≥ 0,8, diện tích ≥ 30%, kéo dài ít nhất hai tháng liên tiếp; khảo sát độ nhạy ngưỡng.

Không nội suy để biến dữ liệu thiếu thành quan sát thật. Độ phân giải lưới xử lý không đồng nghĩa độ phân giải thực của nguồn ảnh. Kết quả tương quan và ngưỡng hạn mang tính nghiên cứu, chưa được xác nhận đầy đủ bằng quan trắc độc lập.

## 4. Chức năng

### Người dùng

- Đăng ký, xác thực email bằng OTP, đăng nhập bằng mật khẩu hoặc Google, khôi phục mật khẩu, đăng xuất.
- Tổng quan, bản đồ WebGIS, lựa chọn thời gian và lớp dữ liệu.
- Phân tích khí hậu, NDVI, LST, TVDI; thống kê và xuất CSV tại các chức năng hỗ trợ.
- Đánh giá chất lượng dữ liệu, nghiên cứu TVDI, biểu đồ phân tán, độ nhạy và phân tích xu thế.
- Phân tích tương quan, diện tích khô hạn, đợt hạn ứng viên, biến động không gian và đối chiếu gián tiếp với độ ẩm đất.
- So sánh hai giai đoạn và yêu cầu Gemini nhận xét kết quả.

### Quản trị viên

- Dashboard, quản lý tài khoản, trạng thái và vai trò USER/ADMIN.
- Theo dõi hoạt động phân tích và xuất CSV.
- Quản lý cấu hình lớp bản đồ qua API quản trị.
- Yêu cầu đồng bộ thủ công, theo dõi nhật ký và chất lượng dữ liệu theo tháng.

Chức năng bài báo khoa học đã được loại bỏ.

## 5. Kiến trúc

```mermaid
flowchart TD
    U[Người dùng / Admin] --> F[React - Leaflet]
    F -->|REST API / JWT| B[Flask]
    B --> D[(PostgreSQL / PostGIS)]
    B --> G[Google Earth Engine]
    B --> A[Gemini API]
    B --> R[CSV / JSON nghiên cứu]
    F -->|Tile| G
    M[Mail Worker] --> D
    M --> S[Gmail SMTP]
    W[Sync Worker] --> D
    W --> G
```

## 6. Cấu trúc thư mục

```text
WebGIS_QuangTri/
├── backend/
│   ├── commands/
│   ├── models/
│   ├── routes/
│   ├── security/
│   ├── services/
│   ├── app.py
│   ├── config.py
│   ├── extensions.py
│   ├── migrate_otp.py
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── public/
│   ├── src/
│   │   ├── components/
│   │   ├── context/
│   │   ├── layouts/
│   │   ├── pages/
│   │   ├── services/
│   │   └── styles/
│   ├── package.json
│   └── .env.example
├── database/
│   ├── migrations/
│   ├── schema.sql
│   └── usage_events.sql
├── data/
│   ├── boundaries/
│   ├── climate/
│   ├── geojson/
│   ├── quality/
│   ├── raster/
│   ├── reference/
│   ├── research_completion/
│   ├── trends/
│   └── tvdi/
├── scripts/
│   ├── charts/
│   ├── preprocessing/
│   ├── setup/
│   ├── trends/
│   ├── tvdi/
│   ├── workers/run_sync_worker.py
│   └── check_research.py
├── tests/
├── postman/
├── .gitignore
└── README.md
```

Cấu trúc trên phản ánh việc sắp xếp scripts/tests sau bản ZIP; lược bỏ các tệp phụ và thư mục sinh tự động.

## 7. Cài đặt

### 7.1. Yêu cầu

Python 3.12, Node.js/npm (môi trường đã sử dụng Node.js 24), PostgreSQL 17 và PostGIS, Git, tài khoản GEE có quyền truy cập AOI. Gemini API và Gmail SMTP cần cấu hình riêng để sử dụng các chức năng tương ứng.

### 7.2. Mã nguồn và thư viện

```powershell
git clone https://github.com/phuonghoang123456/WebGIS_QuangTri.git
cd WebGIS_QuangTri
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend/requirements.txt
python -m pip install numpy pandas scipy matplotlib
```

Nhóm thư viện cuối phục vụ các script nghiên cứu/biểu đồ. Với dự án đã cài đặt, không cần tạo lại venv.

### 7.3. PostgreSQL

Tạo role `webgis_app` có mật khẩu riêng và database `webgis_quangtri` thuộc role đó bằng pgAdmin hoặc psql. Trong database mới, sử dụng tài khoản có quyền phù hợp:

```sql
CREATE EXTENSION IF NOT EXISTS postgis;
```

**Quan trọng:** các SQL lịch sử trong `database/` có thể chứa bảng đã loại bỏ. Không chạy toàn bộ các tệp SQL cũ một cách máy móc. Để triển khai sạch, cần schema đã đối chiếu với 10 bảng ứng dụng ở mục 9, bao gồm quyền truy cập, sequence, khóa và dữ liệu ranh giới. Bản ZIP được đối chiếu chưa chứng minh có một script khởi tạo sạch hoàn chỉnh. Có thể xuất schema hiện hành từ máy đang vận hành:

```powershell
& "C:\Program Files\PostgreSQL\17\bin\pg_dump.exe" -U postgres -d webgis_quangtri --schema-only --no-owner --no-privileges -f database/schema_current.sql
```

Schema-only không chứa bản ghi ranh giới hay dữ liệu nghiệp vụ; cần nạp riêng dữ liệu GIS cần thiết và cấp quyền cho role ứng dụng. Không đưa dữ liệu tài khoản, OTP hoặc mật khẩu lên GitHub.

### 7.4. Biến môi trường Backend

```powershell
Copy-Item backend/.env.example backend/.env
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Chỉ sao chép nếu chưa có `.env`. Sửa `backend/.env`:

```dotenv
DATABASE_URL=postgresql+psycopg://webgis_app:YOUR_PASSWORD@127.0.0.1:5432/webgis_quangtri
JWT_SECRET_KEY=YOUR_NEW_RANDOM_SECRET
JWT_ACCESS_MINUTES=60
GEE_PROJECT=YOUR_GEE_PROJECT
GEE_BOUNDARY_ASSET=YOUR_PRE2025_BOUNDARY_ASSET
FRONTEND_URL=http://127.0.0.1:5173
CORS_ORIGINS=http://127.0.0.1:5173,http://localhost:5173
PRODUCTION=false
GOOGLE_CLIENT_ID=
GEMINI_API_KEY=
GEMINI_MODEL=gemini-flash-lite-latest
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USE_TLS=true
SMTP_USE_SSL=false
SMTP_USERNAME=YOUR_GMAIL
SMTP_PASSWORD=YOUR_APP_PASSWORD
SMTP_FROM_EMAIL=YOUR_GMAIL
```

Thay toàn bộ giá trị mẫu. Tạo JWT secret mới, không sử dụng secret có sẵn trong mẫu cũ. Chọn Gemini model thực sự khả dụng với API key. Gmail cần xác minh hai bước và mật khẩu ứng dụng nếu tài khoản hỗ trợ.

### 7.5. Google Earth Engine và Frontend

```powershell
earthengine authenticate
```

Tài khoản phải có quyền sử dụng project GEE và asset AOI. Cấu hình Google OAuth Web Client với hai origin localhost/127.0.0.1 cổng 5173 nếu sử dụng Google Login.

```powershell
cd frontend
Copy-Item .env.example .env
npm ci
cd ..
```

Chỉ tạo `.env` nếu chưa có; nếu không có lockfile phù hợp, dùng `npm install`. Nội dung `frontend/.env`:

```dotenv
VITE_API_URL=http://127.0.0.1:5000
VITE_GOOGLE_CLIENT_ID=YOUR_GOOGLE_CLIENT_ID
```

Google Client ID phải khớp Backend. Không đặt Gemini key, SMTP password hoặc JWT secret trong biến `VITE_*`.

### 7.6. Khởi tạo đồng bộ và tài khoản quản trị

Sau khi database và schema nghiệp vụ đã sẵn sàng, từ thư mục gốc:

```powershell
python -m scripts.workers.run_sync_worker --init
python -m flask --app backend.app create-admin
```

Chỉ tạo admin khi cần; nhập mật khẩu tối thiểu 12 ký tự theo yêu cầu CLI. Với database cũ thiếu cột OTP, kiểm tra migration `backend/migrate_otp.py` và quyền sở hữu bảng trước khi thực hiện.

## 8. Khởi chạy hệ thống (Windows PowerShell)

Mở bốn terminal độc lập và giữ chúng chạy trong suốt phiên sử dụng.

**Terminal 1 – Backend**

```powershell
cd D:\WebGIS_QuangTri
.\.venv\Scripts\Activate.ps1
python -m flask --app backend.app run --host 127.0.0.1 --port 5000
```

**Terminal 2 – Frontend**

```powershell
cd D:\WebGIS_QuangTri\frontend
npm run dev
```

**Terminal 3 – Mail Worker**

```powershell
cd D:\WebGIS_QuangTri
.\.venv\Scripts\Activate.ps1
python -m flask --app backend.app mail-worker
```

**Terminal 4 – Sync Worker**

```powershell
cd D:\WebGIS_QuangTri
.\.venv\Scripts\Activate.ps1
python -m scripts.workers.run_sync_worker
```

Nếu dùng bản ZIP trước khi sắp xếp thư mục, lệnh tương ứng là `python run_sync_worker.py`. Worker có thể im lặng trong thời gian chờ; Ctrl+C dừng tiến trình.

- Website: http://127.0.0.1:5173
- Backend: http://127.0.0.1:5000
- Health: http://127.0.0.1:5000/api/health
- Đồng bộ quản trị: http://127.0.0.1:5173/admin/sync

## 9. Cơ sở dữ liệu

Theo danh sách PostgreSQL và ERD sau khi dọn bảng, schema public có **11 bảng**, gồm **10 bảng ứng dụng/GIS** và **1 bảng kỹ thuật PostGIS**.

| Bảng | Vai trò |
|---|---|
| users | Tài khoản, quyền, trạng thái xác thực |
| comparisons | Kết quả so sánh, dữ liệu tham chiếu và nhận xét AI |
| usage_events | Nhật ký hoạt động phân tích và xuất dữ liệu |
| otp_verifications | Mã OTP dạng băm, thời hạn và trạng thái |
| password_reset_tokens | Token khôi phục mật khẩu dạng băm |
| password_reset_mail_requests | Hàng đợi gửi email |
| webgis_layers | Cấu hình lớp bản đồ |
| research_sync_jobs | Nhật ký và trạng thái tác vụ đồng bộ |
| research_sync_months | Kết quả đồng bộ theo tháng dạng JSONB |
| quangtri_boundary_pre2025 | Ranh giới GIS lưu trong PostgreSQL |
| spatial_ref_sys | Bảng hệ tọa độ kỹ thuật của PostGIS |

`users` có quan hệ khóa ngoại với `comparisons`, `usage_events`, `otp_verifications` và `password_reset_tokens`. Các bảng còn lại không có quan hệ FK trực tiếp trong ERD đã cung cấp. Không xóa `spatial_ref_sys`.

Kết quả nghiên cứu lịch sử chủ yếu lưu trong CSV/JSON dưới `data/`; không mô tả toàn bộ raster hoặc 192 tháng như đã nhập PostgreSQL. Ranh giới phân tích GEE lấy từ asset cấu hình, không mặc định lấy từ bảng ranh giới PostgreSQL.

## 10. REST API chính

| Method | Endpoint | Chức năng |
|---|---|---|
| GET | /api/health | Kiểm tra Backend |
| POST | /api/auth/register/request-otp | Yêu cầu OTP đăng ký |
| POST | /api/auth/register | Đăng ký |
| POST | /api/auth/verify-email/request-otp | Yêu cầu OTP xác minh |
| POST | /api/auth/verify-email | Xác minh email |
| POST | /api/auth/login, /api/auth/google | Đăng nhập |
| GET | /api/auth/me | Thông tin phiên |
| POST | /api/auth/logout | Đăng xuất |
| POST | /api/auth/forgot-password, /api/auth/reset-password | Khôi phục mật khẩu |
| GET | /api/boundary, /api/boundary/statistics | Ranh giới và thống kê |
| GET | /api/layers | Cấu hình lớp bản đồ |
| GET | /api/climate/summary, /api/climate/monthly | Khí hậu |
| GET | /api/ndvi/statistics, /api/ndvi/tiles | NDVI |
| GET | /api/lst/statistics, /api/lst/tiles | LST |
| GET | /api/tvdi/statistics, /api/tvdi/tiles | TVDI |
| GET | /api/statistics/dashboard, /api/statistics/index, /api/statistics/monthly | Thống kê |
| POST | /api/comparison | Tạo so sánh |
| GET | /api/comparison/{id} | Đọc so sánh |
| POST | /api/comparison/{id}/assessment | Nhận xét Gemini |
| POST | /api/comparison/{id}/reference | Dữ liệu tham chiếu |
| GET | /api/research/sources, /api/research/summary | Nguồn và tổng quan nghiên cứu |
| GET | /api/research/quality/{kind} | Chất lượng dữ liệu |
| GET | /api/research/tvdi/{kind} | Nghiên cứu TVDI |
| GET | /api/research/trends/{kind} | Xu thế |
| GET | /api/research/final/{kind} | Kết quả nghiên cứu mở rộng |
| POST | /api/usage/events | Ghi hoạt động |
| GET | /api/admin/dashboard, /api/admin/users | Quản trị |
| PATCH | /api/admin/users/{id}/status, /api/admin/users/{id}/role | Trạng thái và quyền |
| GET/PATCH | /api/admin/layers (GET), /api/admin/layers/{id} (PATCH) | Cấu hình lớp |
| POST | /api/admin/layers/reset | Khôi phục cấu hình |
| GET | /api/admin/usage/summary, /api/admin/usage/events | Nhật ký sử dụng |
| GET/POST | /api/admin/sync | Theo dõi / yêu cầu đồng bộ |

Các nhóm `{kind}` là ký hiệu rút gọn, không phải mọi giá trị đều hợp lệ. Ví dụ: quality `completeness`, `summary`, `download`; tvdi `analysis`, `scatter`, `sensitivity`, `resolution`; trends `monthly`, `annual`, `seasonal`, `analysis`; final `correlations`, `areas`, `events`, `validation`, `spatial`, `lagged`, `sensitivity`, `yearly_quality`.

Xem danh sách route thực tế:

```powershell
python -m flask --app backend.app routes
```

API được bảo vệ yêu cầu `Authorization: Bearer <JWT>`; API quản trị yêu cầu vai trò ADMIN.

## 11. Đồng bộ dữ liệu

Sync Worker kiểm tra hàng đợi khoảng 30 giây một lần, tạo tác vụ định kỳ khi chưa có tác vụ trong 24 giờ. Chỉ xử lý tháng đã kết thúc từ năm 2026; thử lại tháng chưa hoàn tất và làm mới các tháng gần đây. Worker dùng khóa PostgreSQL để hạn chế xử lý đồng thời và thử lại tối đa ba lần khi lỗi.

Tác vụ có trạng thái QUEUED, RUNNING, SUCCESS hoặc FAILED. HTTP 202 chỉ xác nhận yêu cầu được tiếp nhận. SUCCESS của tác vụ không đồng nghĩa mọi chỉ tiêu của mọi tháng đạt chất lượng; cần xem payload và trạng thái từng tháng. Worker không chạy thì không có đồng bộ tự động.

## 12. Kiểm tra và bảo trì

```powershell
curl.exe -i http://127.0.0.1:5000/api/health
python -m flask --app backend.app routes
python -m compileall -q backend scripts tests
```

Kiểm tra build Frontend:

```powershell
cd frontend
npm run build
```

Thư mục `tests/` chứa các kiểm thử nguồn dữ liệu, chất lượng, đồng nhất lưới, hồi quy và tính TVDI, API nghiên cứu và dịch vụ mới. Chạy từng module theo cách triển khai của tệp kiểm thử, ví dụ `python -m tests.test_tvdi_regression`. Các kiểm thử GEE cần quyền truy cập và cấu hình thực tế. Không chạy lại toàn bộ pipeline nghiên cứu nếu chỉ muốn mở website.

Kiểm tra thủ công: đăng ký/OTP, đăng nhập, reset mật khẩu, bản đồ, khí hậu, khô hạn, so sánh, Gemini, xuất CSV, phân quyền admin và đồng bộ. Ghi đầu vào, kết quả mong đợi, kết quả thực tế và ảnh minh chứng; không coi build thành công là toàn bộ kiểm thử đã đạt.

## 13. Giới hạn và hướng phát triển

- AOI hiện là Quảng Trị trước sáp nhập; chưa hoàn thiện phân tích theo đơn vị hành chính cấp xã hiện hành.
- Dữ liệu 2010–2025 có tháng thiếu ảnh, độ bao phủ thấp hoặc thiếu cạnh tham chiếu TVDI.
- Phân tích tương quan không chứng minh quan hệ nhân quả; BH-FDR không tự khắc phục tự tương quan chuỗi thời gian.
- Ngưỡng phát hiện đợt hạn còn sơ bộ; chưa hoàn thiện kiểm chứng độc lập bằng quan trắc trạm và sự kiện hạn thực tế.
- GEE, Gemini, SMTP và bản đồ nền phụ thuộc dịch vụ ngoài, quyền truy cập và hạn mức.
- Cần chuẩn hóa SQL khởi tạo sạch, hoàn thiện kiểm thử tích hợp và cấu hình triển khai production (HTTPS, Redis dùng chung, quản lý tiến trình).

## 14. Bảo mật và quản lý mã nguồn

Không commit `.env`, khóa API, thông tin SMTP, JWT secret, dữ liệu xác thực, bản dump chứa thông tin người dùng, `.venv/`, `node_modules/`, `__pycache__/` hoặc tệp `.pyc`. Kiểm tra cả lịch sử Git; nếu thông tin bí mật từng được commit, cần thu hồi và thay mới. Chỉ công bố dữ liệu nghiên cứu phù hợp quyền sử dụng.

## 15. Tài liệu tham khảo kỹ thuật

- Google Earth Engine: https://developers.google.com/earth-engine
- Earth Engine Data Catalog: https://developers.google.com/earth-engine/datasets
- Flask: https://flask.palletsprojects.com/
- React: https://react.dev/
- Leaflet: https://leafletjs.com/
- PostgreSQL: https://www.postgresql.org/docs/
- PostGIS: https://postgis.net/documentation/
- Gemini API: https://ai.google.dev/gemini-api/docs
