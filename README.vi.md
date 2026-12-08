# Phishing URL Detector

[English](README.md)

Phát hiện đường link lừa đảo (phishing) chỉ từ URL, trước khi trang kịp tải. Mô hình huấn luyện trên dữ liệu PhishTank được phục vụ qua FastAPI; extension Chrome kiểm tra mỗi lần chuyển trang và hiện trang cảnh báo kèm lý do.

![Trang cảnh báo](docs/images/warning_page.png)

## Điểm chính

- **Kiểm tra dữ liệu.** Phiên bản đầu đạt 92,6% accuracy, nhưng một luật một dòng ("là phishing nếu URL không bắt đầu bằng `https://www.`") đạt 98,5% trên cùng dữ liệu, vì mọi URL hợp lệ đều bị gắn tiền tố đó. Link rút gọn cũng chỉ xuất hiện ở lớp phishing. Cả hai lỗi đã được loại bỏ, xem [`notebooks/01_data_audit.ipynb`](notebooks/01_data_audit.ipynb).
- **Đánh giá trung thực.** Ba cách chia (ngẫu nhiên, theo tên miền, theo thời gian) và recall tại tỉ lệ báo nhầm cố định 1%, đúng mức mà một cảnh báo trên trình duyệt cần.
- **Một module đặc trưng** (`src/phishdet/features.py`) dùng chung cho huấn luyện và API. Bản đầu có hai bản sao và lỗi regex khiến đặc trưng link rút gọn luôn bằng 0 khi chạy thật; nay có test hồi quy.
- **Giải thích.** API trả về các đặc trưng đóng góp nhiều nhất (SHAP của XGBoost) dưới dạng lý do dễ đọc.
- **Triển khai.** FastAPI + Docker, allowlist cho tên miền phổ biến, nhãn `unknown` cho link rút gọn, extension Manifest V3 với "Continue anyway" (trong phiên) và "Always trust this site" (lưu lại, gỡ được ở trang Options).

## Kết quả

Tập test của **cách chia theo thời gian** (train trên các URL PhishTank cũ hơn, test trên 30% mới nhất; không tên miền nào nằm ở cả hai phía). Ngưỡng chọn trên tập validation tại FPR 1%.

| Mô hình | PR-AUC | Recall | FPR | Precision |
| --- | ---: | ---: | ---: | ---: |
| Logistic regression, 26 đặc trưng | 0,879 | 0,331 | 1,3% | 0,951 |
| XGBoost, 12 đặc trưng gốc | 0,892 | 0,499 | 1,4% | 0,965 |
| XGBoost, 26 đặc trưng | 0,961 | 0,756 | 1,7% | 0,973 |
| TF-IDF ký tự 3–5-gram + logistic regression | 0,969 | 0,658 | 1,0% | 0,981 |
| **Ensemble (trung bình TF-IDF và XGBoost)** | **0,985** | **0,840** | 1,6% | 0,977 |

![Recall theo cách chia](docs/images/recall_by_split.png)

TF-IDF tốt nhất khi URL test giống URL train, nhưng mất khoảng một phần ba recall với phishing mới hơn. Ensemble ổn định nhất qua các cách chia nên được dùng để phục vụ. Toàn bộ kết quả: [`reports/results.md`](reports/results.md).

## Chạy nhanh

```bash
pip install -e ".[dev]"
# đặt các file CSV gốc vào data/raw/ (xem data/raw/README.md)
make data evaluate train
make serve                   # http://127.0.0.1:8000/docs
```

Hoặc tải `phish_model.joblib` từ release mới nhất vào `models/` rồi chạy bằng Docker:

```bash
docker build -t phishing-url-detector .
docker run -p 8000:8000 phishing-url-detector
```

**Extension:** mở `chrome://extensions`, bật Developer mode, chọn *Load unpacked* → thư mục `extension/`.

## Giới hạn

- Danh sách URL hợp lệ là một bản crawl cũ, ít TLD mới như `.app`, `.dev`, nên mô hình có thể cảnh báo nhầm các trang này và số liệu trên còn lạc quan. `scripts/fetch_legit_urls.py` tạo danh sách mới từ Tranco và Common Crawl; `make data` tự dùng khi có file.
- Chỉ dựa vào URL thì không phân biệt được form lừa đảo với form thật trên các nền tảng dùng chung (`docs.google.com`, `web.app`). Cần thêm nội dung trang hoặc dữ liệu uy tín.
- Link rút gọn không được mở ra; API trả `unknown`.

## Giấy phép

MIT
