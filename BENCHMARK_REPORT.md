# Benchmark & Observability Report — Day 14

> Mọi con số dưới đây được lấy trực tiếp từ các file report JSON trong `06-lab-complete/benchmark-observability/develop/reports/` (CP7) và CSV/screenshot của stack observability (CP8).

**Họ tên:** Đào Văn Hiệp (MSSV: 2A202603813)
**Ngày chạy:** 2026-11-26
**Môi trường:** Windows 11 + Python 3.12 (`.venv`) / WSL2 Ubuntu + Docker Desktop 29.9.3

---

## 1. SLO của agent

| SLI | SLO | Lý do chọn ngưỡng này |
|---|---|---|
| p95 latency `/ask` | < 500 ms | Đảm bảo 95% người dùng nhận phản hồi dưới nửa giây theo mặc định của `load_test.py`, không bị che giấu bởi latency trung bình khi có tail latency. |
| Error rate `/ask` | < 2.0 % | Chấp nhận tỷ lệ lỗi upstream ngẫu nhiên nhỏ (`MOCK_ERROR_RATE=0.01`), nhưng vẫn giữ trải nghiệm ổn định và có error budget hợp lý. |
| Accuracy trên golden dataset | ≥ 90 % (mục tiêu sau sửa KB: 100%) | Đảm bảo agent trả lời đúng kiến thức cốt lõi trước khi deploy và phát hiện sớm regression bằng quality gate. |

---

## 2. Benchmark hiệu năng (develop, `load_test.py`)

### 2.1 Concurrency vs latency (agent v2, 300 requests mỗi mức)

Nguồn dữ liệu: `load_v2_c1.json`, `load_v2_c10.json`, `load_v2_c50.json`, `load_v2_c100.json`.

| Concurrency | RPS | p50 (ms) | p95 (ms) | p99 (ms) | Error rate | SLO |
|---:|---:|---:|---:|---:|---:|---|
| 1 | 4.35 | 201.2 | 236.1 | 1714.9 | 0.67% | PASS |
| 10 | 34.49 | 200.3 | 497.4 | 1726.1 | 1.67% | PASS |
| 50 | 62.37 | 419.1 | 1729.4 | 2136.3 | 0.33% | FAIL (p95 > 500ms) |
| 100 | 38.19 | 1217.2 | 5486.1 | 5791.4 | 1.00% | FAIL (p95 > 500ms) |

**Nhận xét:** RPS **không** tăng tuyến tính theo concurrency:
- Từ `c=1` → `c=10`, RPS tăng gần 8 lần (`4.35` → `34.49 req/s`) trong khi `p50` giữ nguyên ~200 ms vì 1 worker async vẫn còn dư năng lực xử lý đồng thời.
- Từ `c=10` → `c=50`, RPS chỉ tăng chưa tới 2 lần (`62.37 req/s`) còn `p95` vọt lên `1729.4 ms` (vi phạm SLO).
- Đến `c=100`, hệ thống bước vào vùng bão hòa hàng đợi (queuing/contention trên 1 tiến trình Uvicorn + event loop), khiến RPS **tụt ngược** xuống `38.19 req/s` và `p95` tăng vọt lên `5486.1 ms`.

### 2.2 Tail latency (`concurrency=20`, 300 requests mỗi mức)

Nguồn dữ liệu: `load_v2_slow_0.json`, `load_v2_slow_0.03.json`, `load_v2_slow_0.1.json`.

| `MOCK_SLOW_RATE` | avg (ms) | p95 (ms) | p99 (ms) |
|---|---:|---:|---:|
| 0 | 214.9 | 488.0 | 513.8 |
| 0.03 (mặc định) | 235.5 | 488.5 | 1680.0 |
| 0.1 | 364.9 | 1694.8 | 1729.7 |

**Nhận xét:**
- **`p99` và `p95`** là hai chỉ số nhạy nhất với request chậm: khi chỉ có 3% request chậm (`MOCK_SLOW_RATE=0.03`), `avg` gần như không đổi (`214.9` → `235.5 ms`), nhưng `p99` nhảy vọt hơn 3 lần (`513.8` → `1680.0 ms`). Khi tỷ lệ chậm lên 10% (`0.1`), cả `p95` (`1694.8 ms`) lẫn `p99` (`1729.7 ms`) đều vượt xa ngưỡng SLO 500 ms, trong khi `avg` vẫn chỉ là `364.9 ms` (< 500 ms).
- **Vì sao không đặt SLO theo average:** giá trị trung bình bị 90–95% request nhanh kéo xuống nên che giấu hoàn toàn trải nghiệm tệ của nhóm người dùng gặp tail latency. Đặt SLO theo `p95`/`p99` phản ánh trung thực độ trễ tệ nhất mà phần lớn người dùng thực sự chịu.

---

## 3. Benchmark chất lượng (develop, `eval/run_eval.py`)

Nguồn dữ liệu: `eval_v1.json`, `eval_v2.json`, `eval_v2_fixed.json`.

| Chỉ số | Agent v1 | Agent v2 | Agent v2 (sau khi sửa KB) |
|---|---|---|---|
| Accuracy | 4.35% (1/23) | 91.30% (21/23) | **100.0% (23/23)** |
| Avg tokens / câu | 57.0 | 109.1 | 114.3 |
| Tổng cost (USD) | \$0.000402 | \$0.000762 | \$0.000796 |
| Cost / câu đúng (USD) | \$0.00040200 | \$0.00003629 | **\$0.00003462** |
| Quality gate | FAIL | PASS (≥ 80%, 0 regression) | **PASS (≥ 100%, 0 regression)** |

**Những câu v2 trả lời sai ban đầu và cách bạn sửa:**

| ID | Keyword bị thiếu | Bạn đã sửa gì |
|---|---|---|
| `security-02` | `token`, `hết hạn`, `chữ ký` | Thêm entry vào `KNOWLEDGE_BASE` trong `develop/utils/mock_llm.py` (và đồng bộ sang `production/utils/mock_llm.py`) với từ khóa `["jwt", "api key"]` giải thích JWT là token không trạng thái có chữ ký số và thời gian hết hạn (`exp`), khác với API key tĩnh. |
| `scaling-03` | `cpu`, `memory`, `custom metrics` | Thêm entry vào `KNOWLEDGE_BASE` với từ khóa `["hpa", "kubernetes"]` giải thích Kubernetes HPA tự động scale pod dựa trên CPU, memory và custom metrics (RPS, độ dài hàng đợi). |

**Nhận xét về trade-off chất lượng / chi phí / latency giữa v1 và v2:**
- Agent v2 thêm bước retrieval (RAG) và ghép context vào prompt nên `avg tokens/câu` tăng gần gấp đôi (`57.0` → `114.3`) và tổng chi phí tăng gần gấp đôi (`$0.000402` → `$0.000796`), đồng thời thêm ~20 ms latency retrieval (`p50`: `166.6 ms` → `196.6 ms`).
- Tuy nhiên, nếu xét theo **"cost / câu đúng"** thì v2 sau khi sửa KB rẻ hơn v1 hơn **11 lần** (`$0.00003462` so với `$0.00040200`), vì v1 tốn tiền nhưng trả lời sai tới 22/23 câu. Do đó, đánh giá hiệu quả chi phí AI phải dùng **cost / câu đúng**, không chỉ nhìn cost / câu.

**Tích hợp Quality Gate vào CI/CD (chặn merge khi giảm chất lượng):**
`eval/run_eval.py` trả về **exit code `0`** khi đạt `--min-accuracy` và không có câu nào bị regression so với `--baseline`, ngược lại trả về **exit code `1`**. Trong GitHub Actions (hoặc GitLab CI), chỉ cần tạo một job chạy trên mỗi Pull Request: khởi động agent mới, chạy:

```yaml
- name: Run agent quality gate
  run: |
    python eval/run_eval.py \
      --url http://localhost:8002 \
      --min-accuracy 1.0 \
      --baseline reports/eval_v2.json
```

Khi `run_eval.py` thoát với exit code `1`, step CI tự động fail và kết hợp với Branch Protection Rule sẽ **chặn merge PR** cho đến khi sửa xong regression.

---

## 4. Observability stack (production — CP8)

### 4.1 Screenshot

- [x] Dashboard Grafana khi đang có tải (thấy rõ Golden Signals) — [`screenshots/grafana-dashboard.png`](screenshots/grafana-dashboard.png)
- [x] Một trace chậm trong Jaeger (thấy span nào chiếm thời gian) — [`screenshots/jaeger-slow-trace.png`](screenshots/jaeger-slow-trace.png)
- [x] Một trace lỗi trong Jaeger (có event `exception`) — [`screenshots/jaeger-error-trace.png`](screenshots/jaeger-error-trace.png)
- [x] Trang Alerts của Prometheus với ít nhất 2 alert đang **firing** — [`screenshots/prometheus-alert-firing.png`](screenshots/prometheus-alert-firing.png)

### 4.2 Thí nghiệm "phá hệ thống"

Đối chiếu thực nghiệm chạy trên stack `k5-day14-observability` và luật trong `prometheus/alert_rules.yml` (`scrape_interval: 5s`, `evaluation_interval: 5s`):

| # | Thay đổi | Alert nào firing | Thời gian từ lúc đổi → firing | Panel nào phản ánh rõ nhất |
|---|---|---|---|---|
| A | `MOCK_ERROR_RATE=0.2` (đã chạy thực tế) | `AgentHighErrorRate` (`18.26% > 5%`) | ~65 giây (`for: 1m` + 1 chu kỳ đánh giá 5s) | Error Rate (%) & HTTP 5xx Requests |
| B | `MOCK_SLOW_RATE=0.3` | `AgentHighLatencyP95` (`p95 > 1s`) | ~125 giây (`for: 2m` + chu kỳ đánh giá) | Latency p50 / p95 / p99 |
| C | `LLM_MODEL=mock-llm-large` / tải cao (đã firing ở `\$3.14/giờ`) | `LLMCostBurnRateHigh` (`> \$2/giờ`) | ~125 giây (`for: 2m` + chu kỳ đánh giá) | LLM Cost Burn Rate (USD/h) & Tokens/s |
| D | `docker pause k5-day14-observability-agent-3` (đã chạy thực tế) | `AgentInstanceDown` (`up == 0`) | ~35 giây (`for: 30s` + chu kỳ scrape 5s) | Active Agent Instances (`up{job="agent"}`) |
| E | `AGENT_VERSION=v1` | **Không có alert nào firing** | N/A | `agent_info{version="v1"}` (nhưng lỗi chất lượng không hiện trên Golden Signals hạ tầng) |

**Thí nghiệm E không làm alert nào firing. Bạn sẽ phát hiện loại sự cố này trong production bằng cách nào?**

Sự cố `AGENT_VERSION=v1` là **silent quality degradation** (hạ tầng vẫn trả `200 OK`, latency thậm chí nhanh hơn, chi phí còn rẻ hơn vì không chạy retrieval, nên các alert hạ tầng đều xanh). Để phát hiện trong production cần kết hợp:
1. **CI/CD Quality Gate trước khi deploy:** chạy `eval/run_eval.py --min-accuracy ... --baseline ...` chặn merge/deploy ngay khi accuracy giảm hoặc có regression.
2. **Online evaluation & canary monitoring:** chạy eval định kỳ (synthetic probes) trên production bằng golden dataset, theo dõi phân bố token/chi phí bất thường (ví dụ `avg_tokens` tụt đột ngột khi mất bước RAG), và thu thập phản hồi người dùng (thumbs down / escalation rate) kèm LLM-as-a-judge trên mẫu traffic thật.

### 4.3 Debug bằng trace

Trace chậm trích xuất từ Jaeger và khớp trực tiếp với log JSON của container `agent`:

- `trace_id`: `b64d1803a995cef936e2e5462e2f0e4b`
- Tổng thời gian: **1717.0 ms**
- Span chiếm nhiều thời gian nhất: **`llm.generate`** (**1692.7 ms**, chiếm **98.6%** tổng thời gian request; phần còn lại ~24.3 ms là retrieval + overhead HTTP)
- Dòng log tương ứng (grep theo `trace_id`):

```json
{"ts": "2026-11-26T10:29:38.815505+00:00", "level": "INFO", "service": "observable-agent", "instance": "244fb1b92ae6", "event": "llm_call", "trace_id": "b64d1803a995cef936e2e5462e2f0e4b", "span_id": "d7ddf9fd7d513e2a", "request_id": "aa35d52db950", "model": "mock-llm-small", "agent_version": "v2", "input_tokens": 76, "output_tokens": 39, "cost_usd": 3.5e-05, "llm_ms": 1692.7}
{"ts": "2026-11-26T10:29:38.816301+00:00", "level": "INFO", "service": "observable-agent", "instance": "244fb1b92ae6", "event": "http_request", "trace_id": "b64d1803a995cef936e2e5462e2f0e4b", "span_id": "d7ddf9fd7d513e2a", "request_id": "aa35d52db950", "method": "POST", "route": "/ask", "status": 200, "ms": 1717.0}
```

Trace lỗi tham chiếu (event `exception`, HTTP 503): `trace_id = d27ef7cde3aad7e412632c8254dc7018`.

---

## 5. Benchmark scaling (production, Locust headless, 100 users, 2 phút — CP8)

Nguồn dữ liệu: `benchmark-results/scale_1_stats.csv` và `benchmark-results/scale_3_stats.csv` (hàng `Aggregated`; hàng `POST /ask` ghi chú trong ngoặc).

| Số instance | RPS | p50 (ms) | p95 (ms) | p99 (ms) | Failures |
|---:|---:|---:|---:|---:|---|
| 1 | 59.61 *(POST /ask: 54.07)* | 280 *(290)* | 1700 *(1700)* | 2800 *(2900)* | 62 / 6495 (0.95%) |
| 3 | 63.14 *(POST /ask: 57.55)* | 210 *(220)* | 1700 *(1700)* | 2400 *(2500)* | 69 / 7005 (0.98%) |

**Giải thích kết quả:**
- Khi scale từ 1 → 3 instance, **`p50` giảm rõ** (`280 ms` → `210 ms`; riêng `GET /health` giảm từ `36 ms` → `9 ms`), **`p99` giảm** (`2800 ms` → `2400 ms`) và RPS tăng từ `59.61` lên `63.14 req/s` nhờ giảm tranh chấp CPU và hàng đợi trên từng container.
- Tuy nhiên, **`p95` vẫn giữ nguyên `1700 ms`** ở cả hai cấu hình. Lý do: nút thắt của `p95` không nằm ở CPU của agent mà nằm ở **tail latency của upstream LLM** (`MOCK_SLOW_RATE=0.03`, cộng thêm `1500 ms` mỗi request chậm). Scale ngang thêm container chỉ giảm tải nội bộ, muốn hạ `p95` do upstream chậm cần thêm **timeout + retry/hedging**, **semantic caching**, hoặc **fallback model nhanh hơn**.

---

## 6. Kết luận

- 3 điều học được về benchmark & observability:
  1. **Không đánh giá hiệu năng bằng latency trung bình:** `avg` che giấu tail latency; phải dùng `p95`/`p99` để đặt SLO và phát hiện suy giảm trải nghiệm thật.
  2. **Ba trụ cột Observability bổ trợ nhau:** Metrics (Prometheus/Grafana) cho biết *hệ thống đang bất thường*, Traces (OpenTelemetry/Jaeger) chỉ ra *bước nào chậm/lỗi* (`llm.generate` chiếm 98.6%), còn Structured JSON Logs gắn `trace_id` cung cấp ngữ cảnh chi tiết để debug.
  3. **Chất lượng AI cần benchmark riêng (Eval + Quality Gate):** alert hạ tầng không bắt được lỗi giảm độ chính xác (như tụt về `v1`), và hiệu quả chi phí AI phải đo bằng **cost / câu đúng** thay vì chỉ cost / câu.
- Nếu đưa agent lên production thật, các metric / alert nên bổ sung:
  - **Rate-limit & Budget saturation metrics:** tỷ lệ `429` và `402`, phần trăm ngân sách ngày đã dùng (`cost_budget_used_ratio > 0.8`).
  - **Redis health & latency:** `redis_up == 0` và độ trễ lệnh Redis (ảnh hưởng trực tiếp `/ready`, rate limit, cost guard).
  - **LLM Quality & Drift:** tỷ lệ câu trả lời fallback/không tìm thấy tài liệu RAG (`retrieval_hit_rate`), tỷ lệ feedback tiêu cực từ người dùng và kết quả synthetic eval định kỳ.
