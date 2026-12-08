# Phishing URL Detector

[Demo trực tuyến](https://phishing-url-detector.onrender.com) (máy chủ miễn phí: lần mở đầu có thể mất khoảng 1 phút để khởi động) · [English](README.md)

Phát hiện đường link lừa đảo (phishing) chỉ từ URL, trước khi trang kịp tải. Mô hình huấn luyện trên dữ liệu PhishTank được phục vụ qua FastAPI; extension Chrome kiểm tra mỗi lần chuyển trang và hiện trang cảnh báo kèm lý do.

![Trang cảnh báo](docs/images/warning_page.png)

## Điểm chính

- **Kiểm tra dữ liệu.** Phiên bản đầu đạt 92,6% accuracy, nhưng một luật một dòng ("là phishing nếu URL không bắt đầu bằng `https://www.`") đạt 98,5% trên cùng dữ liệu, vì mọi URL hợp lệ đều bị gắn tiền tố đó. Link rút gọn cũng chỉ xuất hiện ở lớp phishing. Cả hai lỗi đã được loại bỏ, xem [`notebooks/01_data_audit.ipynb`](notebooks/01_data_audit.ipynb).
- **Đánh giá trung thực.** Ba cách chia (ngẫu nhiên, theo tên miền, theo thời gian) và recall tại tỉ lệ báo nhầm cố định 1%, đúng mức mà một cảnh báo trên trình duyệt cần.
- **Nền tảng hosting.** Hosting miễn phí (`web.app`, `vercel.app`, `streamlit.app`, ...) gần như chỉ có trong danh sách phishing nên mọi trang trên đó đều bị cảnh báo. Đã thu thập trang hợp lệ của 28 nền tảng từ Common Crawl và gán trọng số theo nền tảng khi huấn luyện.
- **Một module đặc trưng** (`src/phishdet/features.py`) dùng chung cho huấn luyện và API. Bản đầu có hai bản sao và lỗi regex khiến đặc trưng link rút gọn luôn bằng 0 khi chạy thật; nay có test hồi quy.
- **Giải thích.** API trả về các đặc trưng đóng góp nhiều nhất (SHAP của XGBoost) dưới dạng lý do dễ đọc.
- **Triển khai.** FastAPI + Docker, allowlist cho tên miền phổ biến, nhãn `unknown` cho link rút gọn, extension Manifest V3 với "Continue anyway" (trong phiên) và "Always trust this site" (lưu lại, gỡ được ở trang Options).

## Kết quả

Tập test của **cách chia theo thời gian** (train trên các URL PhishTank cũ hơn, test trên 30% mới nhất; không tên miền nào nằm ở cả hai phía). Ngưỡng chọn trên tập validation tại FPR 1%.

| Mô hình | PR-AUC | Recall | FPR | Precision |
| --- | ---: | ---: | ---: | ---: |
| Logistic regression, 26 đặc trưng | 0,764 | 0,273 | 1,7% | 0,922 |
| XGBoost, 12 đặc trưng gốc | 0,860 | 0,436 | 2,1% | 0,936 |
| XGBoost, 26 đặc trưng | 0,910 | 0,532 | 1,3% | 0,968 |
| TF-IDF ký tự 3–5-gram + logistic regression | 0,931 | 0,601 | 1,5% | 0,967 |
| **Ensemble (trung bình TF-IDF và XGBoost)** | **0,949** | **0,629** | 1,3% | 0,973 |

![Recall theo cách chia](docs/images/recall_by_split.png)

TF-IDF tốt nhất ở cách chia ngẫu nhiên (recall 0,922) nhưng giảm còn 0,601 với phishing mới từ tên miền chưa gặp. Ensemble ổn định nhất qua các cách chia nên được dùng để phục vụ. Toàn bộ kết quả: [`reports/results.md`](reports/results.md).

Dữ liệu sau khi làm sạch: 39.603 URL phishing (PhishTank, bản 14/10/2025) và 60.000 URL hợp lệ (54.679 từ danh sách cũ, 5.321 lấy mới từ Common Crawl, trong đó 4.397 trang trên các nền tảng hosting như `github.io`, `vercel.app`, `streamlit.app`), 42.284 tên miền.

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

**Extension:** mở `chrome://extensions`, bật Developer mode, chọn *Load unpacked* → thư mục `extension/`. Địa chỉ API đổi được ở trang Options của extension, ví dụ sang bản demo `https://phishing-url-detector.onrender.com`.

## Giới hạn

- Phần lớn URL hợp lệ vẫn đến từ danh sách cũ, mẫu Common Crawl còn nhỏ (khoảng 5 nghìn URL). Các nền tảng ít mẫu hợp lệ như `github.io` vẫn có thể bị cảnh báo nhầm; nút "Always trust this site" của extension xử lý trường hợp trang cá nhân.
- Chỉ dựa vào URL thì không phân biệt được form lừa đảo với form thật trên các nền tảng dùng chung (`docs.google.com`, `web.app`). Cần thêm nội dung trang hoặc dữ liệu uy tín.
- Link rút gọn không được mở ra; API trả `unknown`.

## Giấy phép

MIT
