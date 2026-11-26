# Day 14 Lab — Mission Answers

## Part 1 — Localhost vs Production

### Exercise 1.1 — Các vấn đề ở bản develop

Các dòng dưới đây dẫn tới [`01-localhost-vs-production/develop/app.py`](01-localhost-vs-production/develop/app.py).

| Dòng | Vấn đề | Ảnh hưởng khi triển khai |
|---|---|---|
| 17–18 | API key mẫu và URL cơ sở dữ liệu có thông tin xác thực nằm trực tiếp trong mã. | Nếu dùng thông tin thật, ai đọc được repo hoặc lịch sử Git đều có thể thấy. Việc đổi secret cũng phải sửa mã. |
| 21–22 | `DEBUG` và `MAX_TOKENS` là các giá trị cố định, thiếu cấu hình theo môi trường. | Muốn dùng cấu hình khác giữa máy cá nhân và môi trường triển khai phải sửa mã. Hai biến này cũng chưa được nối vào xử lý request. |
| 33–38 | Dùng `print()` để in câu hỏi, câu trả lời và cả giá trị API key mẫu. | Dữ liệu có thể xuất hiện trong log tập trung. Dòng log tự do cũng khó lọc theo sự kiện hoặc mức độ. |
| 25–43 | App chỉ có `/` và `/ask`, thiếu liveness và readiness check. | Nền tảng thiếu tín hiệu riêng để biết khi nào nên khởi động lại app và khi nào có thể gửi traffic. |
| 51 | Chỉ lắng nghe trên `localhost`. | Trong container, request chuyển vào cổng container từ bên ngoài sẽ không tới socket chỉ mở trên loopback. |
| 52 | Cổng `8000` được ghi cố định. | Nếu nền tảng cấp cổng khác qua `PORT`, app không mở đúng cổng mà nền tảng chờ. |
| 53 | `reload=True` được bật cố định. | Chế độ theo dõi tệp và tự khởi động lại phù hợp khi sửa code local. Khi triển khai, tiến trình theo dõi làm tăng chi phí và khiến vòng đời app phụ thuộc vào thay đổi tệp. |

### Exercise 1.2 — Chạy bản develop

Chạy thử trên Windows với Python 3.12.2, FastAPI 0.115.0 và Uvicorn 0.30.0. Cổng 8000 đang được sử dụng nên bản develop được chạy bằng `python -m uvicorn app:app --host 127.0.0.1 --port 18034` từ thư mục `01-localhost-vs-production/develop`. Môi trường chạy đặt `PYTHONIOENCODING=utf-8` để `print()` ghi được tiếng Việt khi chuyển hướng log.

`ask_agent(question: str)` nhận `question` qua query string. Có thể gọi lại bằng lệnh sau.

```bash
curl -i -X POST 'http://127.0.0.1:18034/ask?question=Hello'
```

Trong lần chạy thực tế, gửi request qua `urllib.request` và nhận `HTTP 200` với body sau.

```json
{"answer":"Đây là câu trả lời từ AI agent (mock). Trong production, đây sẽ là response từ OpenAI/Anthropic."}
```

Gửi cùng câu hỏi trong JSON body mà thiếu query string trả `422`, với lỗi ở `query.question`. `GET /health` trả `404`, cho thấy bản này chạy được `/ask` nhưng chưa có endpoint kiểm tra tiến trình.

### Exercise 1.3 — So sánh develop và production

Tham chiếu mã bản nâng cao trong [`production/app.py`](01-localhost-vs-production/production/app.py) và [`production/config.py`](01-localhost-vs-production/production/config.py).

| Tính năng | Develop | Production | Vì sao quan trọng? |
|---|---|---|---|
| Cấu hình và secret | Giá trị nằm trong mã, dòng 17–22. | `config.py:17–35` đọc biến môi trường. `config.py:37–45` kiểm tra `AGENT_API_KEY` khi `ENVIRONMENT=production`. | Có thể thay đổi cấu hình và secret giữa các môi trường bằng cùng một bản mã. |
| Bind, cổng và reload | `localhost:8000`, luôn reload, dòng 49–53. | `app.py:194–198` dùng `settings.host`, `settings.port` và `settings.debug`. Mặc định là `0.0.0.0`, `8000` và tắt debug. | Container nhận request qua mạng và dùng được cổng do nền tảng cấp. |
| Health và readiness | Thiếu `/health` và `/ready`. | `app.py:135–161` có `/health` báo tiến trình còn sống, `/ready` trả `503` khi cờ sẵn sàng chưa bật. | Tách quyết định khởi động lại tiến trình khỏi quyết định đưa instance vào phục vụ traffic. |
| Logging | `print()` nội dung request, response và key, dòng 33–38. | `app.py:27–32, 110–122` dùng `logging`, mức log và thông tin sự kiện. Log request ghi độ dài câu hỏi và địa chỉ client, response ghi độ dài câu trả lời. Formatter hiện chèn chuỗi `%(message)s` trực tiếp nên một số dòng vẫn có thể sai JSON khi message chứa dấu ngoặc kép. | Dễ tìm sự kiện khi xử lý lỗi và giảm dữ liệu nhạy cảm được ghi. Hệ thống thu thập log cần JSON hợp lệ để đọc các trường ổn định. |
| Shutdown | Dùng vòng đời mặc định của Uvicorn, chưa có bước dọn dẹp riêng trong app. | `app.py:39–67` khai báo lifespan, hạ cờ readiness khi dừng và có chỗ cho logic dọn dẹp. Uvicorn quản lý việc chờ request đang xử lý trước khi gọi shutdown của app. | Giúp giảm request bị ngắt trong lúc cập nhật và cho app cơ hội đóng tài nguyên đúng cách. |

Ví dụ đối chiếu trực tiếp là cổng cố định ở `develop/app.py:52`, được thay bằng `settings.port` ở `production/app.py:197`. Giá trị `settings.port` được đọc từ biến `PORT` ở `production/config.py:18`.

Đã chạy `python app.py` trong thư mục `production` với `HOST=127.0.0.1`, `PORT=18035`, `DEBUG=false` và `ENVIRONMENT=staging`. Kết quả trên cổng 18035 xác nhận app dùng cấu hình từ môi trường.

| Request | HTTP | Kết quả quan sát |
|---|---:|---|
| `POST /ask` với `{"question":"Hello"}` | 200 | Body có `question`, câu trả lời mock và `model` bằng `gpt-4o-mini`. |
| `GET /health` | 200 | `status` bằng `ok` và `environment` bằng `staging`. |
| `GET /ready` | 200 | `{"ready":true}`. |

So sánh shutdown ở trên dựa trên mã nguồn. Lần chạy này kiểm tra các endpoint qua HTTP.

## Part 2 — Docker

### Exercise 2.1 — Dockerfile cơ bản

1. Base image là `python:3.11` theo lệnh `FROM` trong [Dockerfile bản develop](02-docker/develop/Dockerfile).
2. Working directory là `/app`. Các lệnh tiếp theo và tiến trình `python app.py` chạy từ thư mục này.
3. Dockerfile copy `requirements.txt` rồi cài dependencies trước khi copy mã nguồn. Nếu chỉ sửa `app.py`, Docker có thể tái sử dụng lớp `pip install`. Khi `requirements.txt` đổi, lớp cài đặt được tạo lại.
4. `CMD` cung cấp lệnh hoặc tham số mặc định. Image này dùng `CMD ["python", "app.py"]`, nên tham số sau tên image trong `docker run` sẽ thay thế lệnh đó. `ENTRYPOINT` chọn chương trình chính. Khi dùng `ENTRYPOINT` dạng exec cùng `CMD`, tham số từ `CMD` hoặc từ `docker run` được truyền vào chương trình chính. Có thể thay chương trình này bằng `docker run --entrypoint`.

### Exercise 2.2 — Build và chạy container develop

```bash
# Chạy từ gốc repo
docker build -f 02-docker/develop/Dockerfile -t my-agent:develop .
docker run --rm -p 127.0.0.1:18042:8000 my-agent:develop
# Gửi request từ terminal thứ hai trong lần chạy lại
curl -i -X POST 'http://127.0.0.1:18042/ask?question=What%20is%20Docker%3F'
```

Chạy thử trong Ubuntu WSL2. Cổng host `8000` đang được sử dụng nên container develop publish cổng `18042` trên loopback, chuyển tiếp vào cổng `8000` của container.

| Kiểm tra | Kết quả thực tế |
|---|---|
| `GET /health` | `200 OK`, body có `"status":"ok"` và `"container":true`. |
| `POST /ask?question=What%20is%20Docker%3F` | `200 OK`, body ở dưới. |
| `docker logs` | Uvicorn lắng nghe trên `0.0.0.0:8000` trong container. Log có cả hai request với mã `200`. |
| `docker exec … python --version` | `Python 3.11.18`. |

```json
{"answer":"Container là cách đóng gói app để chạy ở mọi nơi. Build once, run anywhere!"}
```

### Exercise 2.3 — Multi-stage build

- Stage `builder` dùng `python:3.11-slim`, cài `gcc`, `libpq-dev` và các gói Python vào `/root/.local`.
- Stage `runtime` dùng một image `python:3.11-slim` mới. Nó copy các gói đã cài sang `/home/appuser/.local`, copy mã app và mock LLM, rồi chạy Uvicorn với hai worker dưới tài khoản `appuser`. Dockerfile có healthcheck gọi `/health`.
- Image cuối giảm dung lượng nhờ base slim và chỉ copy những gì cần khi chạy. Các lớp cài công cụ biên dịch thuộc stage `builder` nên nằm ngoài image xuất ra.

```bash
# Chạy từ gốc repo
docker build -f 02-docker/production/Dockerfile -t my-agent:advanced .
docker images --filter 'reference=my-agent:*'
```

Kết quả đo thực tế bằng `docker images --filter 'reference=my-agent:*'` và `docker image inspect` trên máy:

| Image | Image ID | Disk Usage (`docker images`) | Content Size | Kích thước chính xác (bytes) |
|---|---|---:|---:|---:|
| `my-agent:develop` | `68d44705472b` | `1.67 GB` (~1668 MB) | `426 MB` | `1,667,816,515` |
| `my-agent:advanced` | `92e1d5155822` | `240 MB` | `57.4 MB` | `239,823,760` |

- **Chênh lệch dung lượng:** giảm khoảng **1.43 GB** (~**85.6%** theo Disk Usage / bytes thực tế; giảm **86.5%** theo Content Size), tức bản multi-stage nhẹ hơn gần **7 lần** so với bản develop.

### Exercise 2.4 — Docker Compose và Nginx

```mermaid
flowchart LR
    Client[Client] -->|HTTP 80| Nginx[Nginx]
    subgraph Internal[Docker network internal]
        Nginx -->|Proxy HTTP 8000| Agent[FastAPI agent]
        Agent -.->|depends_on healthy, REDIS_URL 6379| Redis[Redis]
        Agent -.->|depends_on healthy, QDRANT_URL 6333| Qdrant[Qdrant]
        Redis --- RedisData[(redis_data)]
        Qdrant --- QdrantData[(qdrant_data)]
    end
```

Nginx nhận HTTP từ host và chuyển tiếp tới `agent:8000` qua DNS của mạng Compose. Redis và Qdrant dùng volume riêng và phải qua healthcheck trước khi Compose khởi động agent. Các biến môi trường cấu hình địa chỉ nội bộ của hai dịch vụ. Luồng `/ask` hiện chỉ gọi mock LLM, nên bài test qua proxy kiểm chứng đường đi tới agent. Compose mặc định tạo một container agent chứa hai worker Uvicorn. Nginx cấu hình HTTP trên cổng 80. Cổng 443 được map trong Compose nhưng chưa có cấu hình TLS.

Kết quả chạy thực tế stack với `docker compose -f 02-docker/production/docker-compose.yml -p k5-day14-docker up -d --wait`:

- `docker compose ps` cho thấy cả 4 service (`agent`, `nginx`, `redis`, `qdrant`) đều chạy, trong đó `redis`, `qdrant` và `agent` đều đạt trạng thái `Up ... (healthy)`. Chỉ `nginx` publish cổng `80`/`443` ra host; `agent`, `redis`, `qdrant` chỉ mở cổng nội bộ trong mạng `internal`.
- Kiểm thử qua Nginx trên `http://localhost` (mọi response đều có header `Server: nginx` ẩn version nhờ `server_tokens off`, kèm `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `X-XSS-Protection: 1; mode=block`):

| Request qua Nginx | HTTP | Kết quả quan sát |
|---|---:|---|
| `GET http://localhost/` | 200 | `{"app":"AI Agent","version":"2.0.0","environment":"staging"}` |
| `GET http://localhost/health` | 200 | `{"status":"ok","uptime_seconds":29.3,"version":"2.0.0","timestamp":"..."}` |
| `GET http://localhost/ready` | 200 | `{"ready":true}` |
| `POST http://localhost/ask` với `{"question":"What is Docker?"}` | 200 | `{"answer":"Container là cách đóng gói app để chạy ở mọi nơi. Build once, run anywhere!"}` |

Sau khi test xong đã dọn stack bằng `docker compose -f 02-docker/production/docker-compose.yml -p k5-day14-docker down`.

## Part 3 — Cloud Deployment

### Exercise 3.1 / 3.2 — Deploy Agent Part 6 (`06-lab-complete/`)

- **Nền tảng:** Render (Web Service Docker + Render Key Value / Redis)
- **Public URL:** https://daovanhiep-day14-production-agent.onrender.com
- **Chi tiết & lệnh kiểm thử:** xem [`DEPLOYMENT.md`](DEPLOYMENT.md) và ảnh trong thư mục `screenshots/`.

### So sánh `railway.toml` và `render.yaml`

Đối chiếu [`06-lab-complete/railway.toml`](06-lab-complete/railway.toml) và [`06-lab-complete/render.yaml`](06-lab-complete/render.yaml):

| Khía cạnh | `railway.toml` (Railway) | `render.yaml` (Render Blueprint) | Vì sao khác nhau? |
|---|---|---|---|
| **Định dạng & phạm vi** | TOML, chỉ cấu hình build/deploy cho **1 service** hiện tại (`[build]`, `[deploy]`). | YAML Blueprint, mô tả **toàn bộ kiến trúc** (`services:`, có thể gồm web, Redis, database) trong cùng 1 file IaC. | Railway ưu tiên cấu hình nhanh theo từng service qua CLI/Dashboard; Render hướng tới Infrastructure-as-Code quản lý nhiều service đồng bộ từ Git. |
| **Cách khai báo build** | `builder = "DOCKERFILE"`, `dockerfilePath = "Dockerfile"`. | `type: web`, `runtime: docker`, `dockerfilePath: ./Dockerfile`. | Render phân loại rõ loại service (`web`, `worker`, `cron`), còn Railway suy ra từ project/service. |
| **Biến môi trường & Secret** | Không khai báo secret trong `railway.toml`; đặt qua Dashboard hoặc `railway variables set`. | Khai báo trực tiếp `envVars:` trong file, dùng `generateValue: true` (tự sinh key ngẫu nhiên) hoặc `sync: false` (nhập tay trên Dashboard, không commit secret). | Render Blueprint cần biết trước danh sách biến cần cấp khi tạo stack tự động, nhưng vẫn cấm ghi thẳng secret vào Git. |
| **Health check & Restart** | `healthcheckPath = "/health"`, `healthcheckTimeout = 30`, `restartPolicyType = "ON_FAILURE"`, `restartPolicyMaxRetries = 3`. | `healthCheckPath: /health` (camelCase); Render tự quản lý chính sách restart/zero-downtime deploy. | Quy ước đặt tên và mức độ tinh chỉnh restart policy khác nhau giữa hai nền tảng. |

### Exercise 3.3 — Google Cloud Run CI/CD Pipeline

Đọc [`03-cloud-deployment/production-cloud-run/cloudbuild.yaml`](03-cloud-deployment/production-cloud-run/cloudbuild.yaml) và [`service.yaml`](03-cloud-deployment/production-cloud-run/service.yaml):
1. Khi push code lên nhánh `main`, Cloud Build kích hoạt pipeline 4 bước tuần tự (`waitFor`): **(1) `test`** chạy `pytest tests/` trong container `python:3.11-slim` → **(2) `build`** đóng gói Docker image gắn tag `$COMMIT_SHA` và `latest` (tận dụng `--cache-from` để build nhanh) → **(3) `push`** đẩy toàn bộ tag lên Container Registry (`gcr.io/$PROJECT_ID/ai-agent`) → **(4) `deploy`** triển khai lên Cloud Run (`asia-southeast1`) bằng bản image theo `$COMMIT_SHA` vừa build.
2. Cấu hình triển khai đặt sẵn tài nguyên (`1 CPU`, `512Mi RAM`, `timeout 60s`), tự động scale từ `min-instances=1` (tránh cold start) đến `max-instances=10`, và nạp secret (`OPENAI_API_KEY`, `AGENT_API_KEY`) từ **Google Secret Manager** thay vì hardcode.
3. File `service.yaml` định nghĩa service theo chuẩn Knative IaC, bổ sung `containerConcurrency: 80` (tối đa 80 request đồng thời mỗi instance) cùng 2 probe tách biệt: `livenessProbe` gọi `/health` và `startupProbe` gọi `/ready`.

## Part 4 — API Security

### Exercise 4.1 — API Key Authentication (`04-api-gateway/develop/`)

Chạy bản `develop` với `AGENT_API_KEY=secret-key-123` trên cổng `18043` (vì cổng `8000` đang có dịch vụ khác sử dụng) và kiểm thử 3 trường hợp bằng `curl -i`:

- **Không có API key → `401 Unauthorized`:**

```http
HTTP/1.1 401 Unauthorized
content-type: application/json

{"detail":"Missing API key. Include header: X-API-Key: <your-key>"}
```

- **Sai API key (`X-API-Key: wrong-key`) → `403 Forbidden`:**

```http
HTTP/1.1 403 Forbidden
content-type: application/json

{"detail":"Invalid API key."}
```

- **Đúng API key (`X-API-Key: secret-key-123`) → `200 OK`:**

```http
HTTP/1.1 200 OK
content-type: application/json

{"question":"hello","answer":"Tôi là AI agent được deploy lên cloud. Câu hỏi của bạn đã được nhận."}
```

### Exercise 4.2 — JWT Authentication & Role-Based Access (`04-api-gateway/production/`)

Cài `pyjwt` và chạy `04-api-gateway/production/app.py` trên cổng `18044`.

- **Gọi `POST /ask` không có token → `401 Unauthorized`** (có `www-authenticate: Bearer` và các security headers):

```http
HTTP/1.1 401 Unauthorized
www-authenticate: Bearer
content-type: application/json
x-content-type-options: nosniff
x-frame-options: DENY
x-xss-protection: 1; mode=block
referrer-policy: strict-origin-when-cross-origin

{"detail":"Authentication required. Include: Authorization: Bearer <token>"}
```

- **Lấy JWT token tại `POST /auth/token` với tài khoản `student` / `demo123` → `200 OK`** (đã che token):

```http
HTTP/1.1 200 OK
content-type: application/json

{"access_token":"eyJhbGciOiJIUzI1NiIs...<REDACTED>","token_type":"bearer","expires_in_minutes":60,"hint":"Include in header: Authorization: Bearer eyJhbGciOiJIUzI1NiIs..."}
```

- **Kiểm tra phân quyền (RBAC):** gọi `GET /admin/stats` bằng token của `student` (role `user`) trả về `403 Forbidden` (`{"detail":"Admin only"}`).

### Exercise 4.3 — Rate Limiting (`04-api-gateway/production/rate_limiter.py`)

Dùng token của `student` (giới hạn `10 request/phút` theo thuật toán Sliding Window trong `rate_limiter.py`) gửi vòng lặp 12 request liên tiếp tới `POST /ask`:

- **Request 1–10 → `200 OK`** (ví dụ Request 1):

```http
HTTP/1.1 200 OK
content-type: application/json
x-content-type-options: nosniff
x-frame-options: DENY
x-xss-protection: 1; mode=block
referrer-policy: strict-origin-when-cross-origin

{"question":"what is docker?","answer":"Container là cách đóng gói app để chạy ở mọi nơi. Build once, run anywhere!","usage":{"requests_remaining":9,"budget_remaining_usd":1.9e-05}}
```

- **Request 11–12 → `429 Too Many Requests`** (ví dụ Request 11, kèm header `x-ratelimit-*` và `retry-after`):

```http
HTTP/1.1 429 Too Many Requests
x-ratelimit-limit: 10
x-ratelimit-remaining: 0
x-ratelimit-reset: 1795682281
retry-after: 59
content-type: application/json
x-content-type-options: nosniff
x-frame-options: DENY
x-xss-protection: 1; mode=block
referrer-policy: strict-origin-when-cross-origin

{"detail":{"error":"Rate limit exceeded","limit":10,"window_seconds":60,"retry_after_seconds":59}}
```

### Exercise 4.4 — Cost Guard (`04-api-gateway/production/cost_guard.py`)

Sau 10 request thành công của `student`, gọi `GET /me/usage` trả về `200 OK`:

```json
{"user_id":"student","date":"2026-11-26","requests":10,"input_tokens":60,"output_tokens":300,"cost_usd":0.000189,"budget_usd":1.0,"budget_remaining_usd":0.999811,"budget_used_pct":0.0}
```

**Cách hoạt động của Cost Guard:**
1. **Kiểm tra trước khi gọi LLM (`check_budget`):**
   - Kiểm tra ngân sách toàn hệ thống (`global_daily_budget_usd = $10/ngày`): nếu vượt → log `CRITICAL` và chặn bằng `503 Service Unavailable`.
   - Kiểm tra ngân sách từng user (`daily_budget_usd = $1/ngày`): nếu vượt → chặn bằng `402 Payment Required`.
   - Nếu user đã dùng ≥ 80% ngân sách (`warn_at_pct = 0.8`) → ghi `WARNING` log để cảnh báo sớm.
2. **Ghi nhận chi phí sau khi gọi LLM (`record_usage`):** cộng dồn `input_tokens`, `output_tokens` theo đơn giá model (`$0.00015 / 1K input`, `$0.0006 / 1K output`), cập nhật cả record theo ngày của user (`YYYY-MM-DD`) lẫn tổng chi phí toàn hệ thống.
3. **Production note:** Trong ví dụ này dữ liệu lưu in-memory (`dict`), còn trong production cần lưu trong Redis/DB để không mất khi restart và dùng chung được giữa nhiều instance.

**Vì sao cần cả Rate Limit lẫn Cost Guard:**
- **Rate limit** bảo vệ **tốc độ** (số request/phút) để chống spam, brute-force, DoS và tránh quá tải CPU/worker.
- **Cost guard** bảo vệ **tiền** (ngân sách token/USD) vì chi phí LLM phụ thuộc vào độ dài prompt/output chứ không chỉ số lượng request: một user gọi chậm dưới ngưỡng rate limit nhưng mỗi câu cực dài hoặc gọi đều đặn cả ngày vẫn có thể gây hóa đơn rất lớn. Kết hợp cả hai giúp hệ thống vừa ổn định lưu lượng vừa kiểm soát được chi phí.

## Part 5 — Scaling & Reliability

### Exercise 5.1 — Health Check (`/health` vs `/ready`)

Đối chiếu trong [`05-scaling-reliability/develop/app.py`](05-scaling-reliability/develop/app.py) và [`05-scaling-reliability/production/app.py`](05-scaling-reliability/production/app.py):

| Tiêu chí | `GET /health` (Liveness Probe) | `GET /ready` (Readiness Probe) |
|---|---|---|
| **Câu hỏi trả lời** | "Process của agent còn sống không?" | "Instance này đã sẵn sàng nhận traffic chưa?" |
| **Hành động của nền tảng khi fail** | **Restart** container (vì tiến trình treo/deadlock). | **Tạm rút khỏi load balancer** (ngừng route traffic mới, nhưng không restart ngay). |
| **Khi phụ thuộc (Redis) lỗi hoặc đang startup/shutdown** | Vẫn trả `200` (có thể ghi `"status": "degraded"`, `redis_connected: false`), tránh vòng lặp restart vô ích khi lỗi nằm ở Redis. | Trả **`503 Service Unavailable`** (khi `_is_ready == False` hoặc `_redis.ping()` lỗi) để load balancer chuyển request sang instance khỏe mạnh khác. |

### Exercise 5.2 — Graceful Shutdown

Trong [`05-scaling-reliability/develop/app.py`](05-scaling-reliability/develop/app.py):
1. Middleware `track_requests` tăng `_in_flight_requests += 1` khi request vào và giảm đi 1 trong `finally` khi xử lý xong.
2. Khi nền tảng gửi `SIGTERM` (lúc deploy bản mới hoặc scale-in), `handle_sigterm` ghi log và Uvicorn kích hoạt phần shutdown của `lifespan` (`timeout_graceful_shutdown=30`):
   - Đặt `_is_ready = False` → `/ready` trả `503` để load balancer ngừng đẩy request mới vào instance này.
   - Chờ `_in_flight_requests` về `0` (tối đa 30 giây) để các request đang chạy hoàn tất trọn vẹn thay vì bị cắt ngang.
   - Đóng tài nguyên và thoát tiến trình an toàn (khác với `SIGKILL` giết ngay lập tức, làm mất request).

### Exercise 5.3 — Stateless Design (Vì sao state trong RAM hỏng khi scale)

- **Stateful (in-memory):** mỗi instance giữ một `dict` riêng trong RAM. Khi chạy 3 instance sau load balancer, Request 1 của User A rơi vào Instance 1 (lưu history vào RAM Instance 1), nhưng Request 2 lại được route sang Instance 2 → Instance 2 không thấy lịch sử hội thoại → mất ngữ cảnh hoặc lỗi session. Ngoài ra, restart container là mất toàn bộ dữ liệu.
- **Stateless + Redis ([`05-scaling-reliability/production/app.py`](05-scaling-reliability/production/app.py)):** mọi session được serialize JSON và lưu vào Redis (`session:{session_id}` với TTL `3600s` qua `setex`). Bất kỳ instance nào nhận request cũng đọc/ghi chung một kho trạng thái trên Redis, giúp scale ngang tự do và không mất session khi một instance bị restart.

### Exercise 5.4 & 5.5 — Load Balancing 3 Instances & `test_stateless.py`

Chạy stack với lệnh (đã tạo `.env.local` trong `05-scaling-reliability/production/`):

```bash
docker compose -f 05-scaling-reliability/production/docker-compose.yml -p k5-day14-scaling up -d --build --scale agent=3 --wait
```

`docker compose ps` xác nhận đủ 5 container chạy ổn định: `agent-1`, `agent-2`, `agent-3`, `redis` đều `healthy`, và `nginx` mở cổng `8080:80` làm reverse proxy round-robin tới `agent:8000` (qua Docker DNS `127.0.0.11`).

Kiểm tra nhanh `/health` và `/ready` qua Nginx (`http://localhost:8080`):
- `GET /health` → `{"status":"ok","instance_id":"instance-f50350","uptime_seconds":39.7,"storage":"redis","redis_connected":true}`
- `GET /ready` → `{"ready":true,"instance":"instance-9c0da4"}`

Kết quả chạy `python 05-scaling-reliability/production/test_stateless.py`:

```text
Session ID: 45b81031-e079-467e-a340-e76e7dea6bf2

Request 1: [instance-f50350]  Q: What is Docker?
Request 2: [instance-9c0da4]  Q: Why do we need containers?
Request 3: [instance-48ea75]  Q: What is Kubernetes?
Request 4: [instance-f50350]  Q: How does load balancing work?
Request 5: [instance-9c0da4]  Q: What is Redis used for?

Total requests: 5
Instances used: {'instance-9c0da4', 'instance-48ea75', 'instance-f50350'}
✅ All requests served despite different instances!

--- Conversation History ---
Total messages: 10
✅ Session history preserved across all instances via Redis!
```

**Giải thích kết quả:**
- 5 request liên tiếp của cùng một `session_id` được Nginx phân phối đều round-robin sang cả **3 instance khác nhau** (`instance-f50350`, `instance-9c0da4`, `instance-48ea75`).
- Khi gọi `GET /chat/{session_id}/history`, hệ thống trả về đủ **10 messages** (5 câu hỏi `user` + 5 câu trả lời `assistant`) không mất tin nào, chứng minh thiết kế stateless lưu session trong Redis hoạt động chính xác khi scale nhiều instance.

Sau khi test xong đã dừng và dọn stack bằng `docker compose -f 05-scaling-reliability/production/docker-compose.yml -p k5-day14-scaling down`.

## Part 6 — Final Project (`06-lab-complete/`)

Đã hoàn thiện toàn bộ các module trong [`06-lab-complete/`](06-lab-complete/) (`app/config.py`, `app/redis_client.py`, `app/auth.py`, `app/rate_limiter.py`, `app/cost_guard.py`, `app/main.py`, `Dockerfile`, `docker-compose.yml`, `.dockerignore`, `.env.example`, `railway.toml`, `render.yaml`) và chạy kiểm tra đầy đủ `python check_production_ready.py` trong WSL2 với Docker (`29.9.3`) + Redis:

```text
================================================================
  📋 Checklist Deliverable
     ✅ Dockerfile (multi-stage, < 500 MB)
     ✅ docker-compose.yml (agent + redis)
     ✅ .dockerignore
     ✅ Health check endpoint (GET /health)
     ✅ Readiness endpoint (GET /ready)
     ✅ API Key authentication
     ✅ Rate limiting
     ✅ Cost guard
     ✅ Config từ environment variables
     ✅ Structured logging
     ✅ Graceful shutdown
     ✅ Public URL ready (Railway / Render config)
----------------------------------------------------------------
  Result: 12/12 tiêu chí đạt · 43/43 checks passed
  🎉 PASS 12/12 — PRODUCTION READY! Deploy nào!
================================================================
```

Một số chỉ số đo được từ script chấm:
- **Docker image:** multi-stage `python:3.11-slim`, user non-root `appuser`, có `HEALTHCHECK`, kích thước **238 MB** (< 500 MB).
- **Rate limiting (stateless Redis):** chặn `429` sau đúng 5 request (`RATE_LIMIT_PER_MINUTE=5`), sau khi restart agent vẫn giữ trạng thái `429` trong Redis.
- **Cost guard:** chặn `402` khi vượt ngân sách (`DAILY_BUDGET_USD` / `MONTHLY_BUDGET_USD`).
- **Readiness vs Liveness:** `/ready` trả `200` khi Redis kết nối và `503` khi Redis mất kết nối; `/health` vẫn trả `200`.
- **Structured logging:** 17/17 dòng log của app là JSON hợp lệ.
- **Graceful shutdown:** nhận `SIGTERM` lúc đang có request → request vẫn trả `200`, process thoát `exit code 0`; `docker stop` tắt êm trong **1.0s** (`exit code 0`).

## AI log

| Đã hỏi AI | AI hỗ trợ | Học viên tự sửa và tự kiểm tra |
|---|---|---|
| Đọc dự án, xác định yêu cầu và làm Part 1. | Đối chiếu hướng dẫn K5 với mã nguồn, xác định các vấn đề, chạy hai app qua HTTP local và soạn câu trả lời từ kết quả thực tế. | Chờ học viên đối chiếu dòng mã, chạy lại lệnh Part 1 và ghi kết quả kiểm tra của mình. |
| Hoàn thiện nốt CP2 (Part 2 — Exercise 2.3 & 2.4). | Đo dung lượng thực tế `my-agent:develop` vs `my-agent:advanced` bằng `docker images`/`docker image inspect`, chạy stack Docker Compose `02-docker/production/`, test các endpoint qua Nginx và cập nhật `MISSION_ANSWERS.md`. | Học viên đối chiếu số liệu đo được trên máy và kiểm tra lại nội dung Part 2. |
| Thực hiện CP3 (Part 4 — API Security). | Cài `pyjwt`, chạy kiểm thử thực tế bản `develop` (401/403/200) và bản `production` (JWT `/auth/token`, vòng lặp 12 request tới 429, `/me/usage`, RBAC `/admin/stats`), che token và cập nhật mục Part 4 vào `MISSION_ANSWERS.md`. | Học viên kiểm tra lại output và phần giải thích Rate Limit vs Cost Guard. |
| Thực hiện CP4 (Part 5 — Scaling & Reliability). | Tạo `.env.local`, build và chạy stack 3 instance `k5-day14-scaling`, chạy `test_stateless.py`, kiểm tra `/health` và `/ready` qua Nginx, dọn stack và cập nhật mục Part 5 vào `MISSION_ANSWERS.md`. | Học viên kiểm tra lại kết quả round-robin và giải thích liveness/readiness, stateless. |
| Thực hiện CP5 (Part 6 — Final Project `06-lab-complete/`). | Hoàn thiện toàn bộ `TODO` trong `app/` và các file Docker/Compose/Railway/Render, chạy `check_production_ready.py` trong WSL2 đạt `PASS 12/12` (43/43 checks) và dán checklist vào `MISSION_ANSWERS.md`. | Học viên đọc hiểu từng tiêu chí trong `06-lab-complete/` và xác nhận không sửa `check_production_ready.py`. |
