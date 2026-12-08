# Phishing URL Detector

**Phát hiện link lừa đảo chỉ từ URL, trước khi trang kịp tải.**

[![CI](https://github.com/LeNgocThienY/phishing-url-detector/actions/workflows/ci.yml/badge.svg)](https://github.com/LeNgocThienY/phishing-url-detector/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![scikit-learn](https://img.shields.io/badge/scikit--learn-1.x-F7931E?logo=scikitlearn&logoColor=white)
![XGBoost](https://img.shields.io/badge/XGBoost-3.x-189FDD)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)
![Chrome](https://img.shields.io/badge/Chrome_extension-MV3-4285F4?logo=googlechrome&logoColor=white)
[![Streamlit](https://img.shields.io/badge/Demo-Streamlit-FF4B4B?logo=streamlit&logoColor=white)](https://phishing-url-detector-demo.streamlit.app)

[**Demo trực tuyến**](https://phishing-url-detector-demo.streamlit.app) · [Chạy nhanh](#chạy-nhanh) · [English](README.md)

<img src=".github/assets/extension_demo.gif" alt="Extension Chrome chặn một link lừa đảo rồi mở một trang bình thường" width="100%">

<table>
  <tr>
    <td><h3>0,63</h3>recall với phishing mới từ tên miền chưa gặp</td>
    <td><h3>1,3%</h3>link an toàn bị báo nhầm</td>
    <td><h3>0,949</h3>PR-AUC</td>
    <td><h3>~2 ms</h3>mỗi URL trên CPU</td>
    <td><h3>99,6k</h3>URL trong bộ dữ liệu</td>
  </tr>
</table>

## Nội dung

- [Bài toán](#bài-toán)
- [Kiến trúc](#kiến-trúc)
- [Kết quả](#kết-quả)
- [Chạy nhanh](#chạy-nhanh)
- [Cách chạy từng phần](#cách-chạy-từng-phần)
- [Cấu trúc thư mục](#cấu-trúc-thư-mục)
- [Giới hạn](#giới-hạn)

## Bài toán

Trang lừa đảo thường chỉ tồn tại vài giờ, nên blocklist hay cập nhật không kịp. Dự án chấm điểm một link chỉ dựa trên chuỗi URL, để trình duyệt cảnh báo trước khi trang mở ra.

| Thách thức | Giải pháp |
|---|---|
| Mỗi nguồn ghi cùng một host theo cách khác nhau. | Chuẩn hóa mọi URL (bỏ scheme và `www.`) trước khi tính đặc trưng. |
| Chia ngẫu nhiên có thể để cùng một tên miền nằm ở cả train và test, khiến mô hình học thuộc tên miền. | Đánh giá trên ba cách chia (ngẫu nhiên, theo tên miền, theo thời gian) và báo cáo cách chia theo thời gian. |
| Người dùng sẽ bỏ qua cảnh báo nếu nó hay bật sai trên trang an toàn. | Đặt ngưỡng ở mức báo nhầm 1% và so sánh mô hình bằng recall. |
| Kẻ tấn công và trang bình thường đều dùng hosting miễn phí như `web.app`, `pages.dev`. | Thêm 5,3k URL an toàn từ 28 nền tảng hosting và đặt trọng số mẫu theo nền tảng. |
| Đặc trưng có thể khác nhau giữa lúc huấn luyện và lúc chạy API. | Dùng chung một file `features.py` và kiểm tra phiên bản khi tải mô hình. |

## Kiến trúc

<img src=".github/assets/architecture.png" alt="Pipeline huấn luyện và luồng phục vụ" width="100%">

| Công cụ | Vai trò |
|---|---|
| **scikit-learn** | TF-IDF n-gram ký tự, hồi quy logistic, chia theo nhóm, độ đo |
| **XGBoost** | Cây tăng cường trên 26 đặc trưng URL; giá trị SHAP giải thích mỗi cảnh báo |
| **tld** | Tách tên miền đăng ký cho đặc trưng, cách chia dữ liệu và allowlist |
| **Common Crawl, Tranco** | Nguồn URL an toàn ([`scripts/fetch_legit_urls.py`](scripts/fetch_legit_urls.py)) |
| **FastAPI, Docker** | Endpoint `/predict` trong image chỉ dùng CPU |
| **Extension Chrome (MV3)** | Kiểm tra mỗi lần mở trang và hiện trang cảnh báo |
| **Streamlit** | Demo web công khai |
| **pytest, ruff, GitHub Actions** | Test và lint ở mỗi lần push |

## Kết quả

Mô hình học trên các báo cáo PhishTank cũ hơn và được test trên 30% mới nhất, từ các tên miền không có trong tập train. Ngưỡng của mỗi mô hình được đặt ở mức báo nhầm 1% trên tập validation.

| Mô hình | PR-AUC | Recall | Tỉ lệ báo nhầm | Precision |
|---|---:|---:|---:|---:|
| Hồi quy logistic, 26 đặc trưng | 0,764 | 0,273 | 1,7% | 0,922 |
| XGBoost, 12 đặc trưng cơ bản | 0,860 | 0,436 | 2,1% | 0,936 |
| XGBoost, 26 đặc trưng | 0,910 | 0,532 | 1,3% | 0,968 |
| TF-IDF n-gram ký tự 3-5 + hồi quy logistic | 0,931 | 0,601 | 1,5% | 0,967 |
| **Ensemble: TF-IDF + XGBoost (đang dùng)** | **0,949** | **0,629** | **1,3%** | **0,973** |

<img src=".github/assets/results.png" alt="Recall tại mức báo nhầm 1% của từng mô hình và cách chia" width="100%">

**Phát hiện chính**

- **Chia ngẫu nhiên đánh giá quá cao:** TF-IDF bắt được 92% phishing khi chia ngẫu nhiên nhưng chỉ 60% khi chia theo thời gian.
- **Ensemble cho kết quả tốt nhất:** n-gram bắt từ ngữ giả mạo, còn đặc trưng URL bắt cấu trúc như host là IP hay tên thương hiệu nằm trong subdomain. Trung bình hai mô hình đạt recall 0,63.
- **Đặc trưng quan trọng hơn mô hình:** recall của XGBoost tăng từ 0,44 lên 0,53 khi mở rộng từ 12 lên 26 đặc trưng.

<details>
<summary><b>Thiết lập đánh giá</b></summary>

- **Dữ liệu:** 39.603 URL phishing (PhishTank, tháng 10/2025) và 60.000 URL an toàn, thuộc 42.284 tên miền đăng ký.
- **Chia theo tên miền:** `GroupShuffleSplit` theo tên miền đăng ký.
- **Chia theo thời gian:** 30% phishing mới nhất vào tập test; bỏ các dòng train có tên miền trùng với tập test.
- **Ngưỡng:** đặt trên 20% dữ liệu train được giữ riêng, nên tỉ lệ báo nhầm trên test gần 1% chứ không đúng bằng 1%.
- **Kết quả đầy đủ:** [`reports/results.md`](reports/results.md) và [`reports/data_report.json`](reports/data_report.json).

</details>

## Chạy nhanh

```bash
git clone https://github.com/LeNgocThienY/phishing-url-detector.git
cd phishing-url-detector
pip install -e ".[dev]"
curl -L -o models/phish_model.joblib \
  https://github.com/LeNgocThienY/phishing-url-detector/releases/latest/download/phish_model.joblib
make serve        # API và trang demo tại http://127.0.0.1:8000
```

```bash
curl -X POST localhost:8000/predict -H "Content-Type: application/json" \
     -d '{"url": "https://appleid-unlock.web.app/signin"}'
# {"label":"phishing","probability":0.9697,"reasons":["words like login / verify / account",
#  "brand name outside the registered domain","path length"],"source":"model", ...}
```

Để cài extension, mở `chrome://extensions`, bật **Developer mode**, bấm **Load unpacked** và chọn thư mục `extension/`.

## Cách chạy từng phần

| Phần | Lệnh | Kết quả |
|---|---|---|
| 1. Thu thập URL an toàn (tùy chọn) | `make legit` | `data/raw/legit_urls_cc.csv` (chậm; nên chạy trên Colab) |
| 2. Tạo bộ dữ liệu | `make data` | `data/processed/urls.parquet`, `reports/data_report.json` |
| 3. So sánh mô hình | `make evaluate` | 5 mô hình x 3 cách chia trong `reports/results.md` |
| 4. Huấn luyện mô hình dùng thật | `make train` | `models/phish_model.joblib`, `models/model_card.json` |
| 5. API | `make serve` | http://127.0.0.1:8000, tài liệu tại `/docs` |
| 6. API trong Docker | `make docker` · `docker run -p 8000:8000 phishing-url-detector` | Cùng API trong container |
| 7. Extension Chrome | **Load unpacked** → `extension/` | Trang cảnh báo cho link lừa đảo |
| 8. Demo web | `streamlit run demo/streamlit_app.py` | Demo trực tuyến, chạy trên máy |
| 9. Test và lint | `make test` · `make lint` | 26 test, ruff |

Bước 2 đến 4 cần các file CSV gốc, mô tả trong [`data/raw/README.md`](data/raw/README.md).

<details>
<summary><b>Kết quả trả về của API</b></summary>

- **`label`:** `phishing`, `legitimate` hoặc `unknown` (với link rút gọn).
- **`probability`:** điểm của mô hình từ 0 đến 1; `null` với tên miền trong allowlist.
- **`threshold`:** điểm mà từ đó URL bị gắn nhãn phishing.
- **`reasons`:** tối đa ba đặc trưng làm tăng điểm nhiều nhất.
- **`source`:** `model`, `allowlist` hoặc `rule`.

</details>

## Cấu trúc thư mục

```text
phishing-url-detector/
├── src/phishdet/
│   ├── features.py        # chuẩn hóa URL và 26 đặc trưng, dùng chung cho train và serve
│   ├── data.py            # đọc, làm sạch, chia ngẫu nhiên / theo tên miền / theo thời gian
│   ├── models.py          # hồi quy logistic, XGBoost, TF-IDF, ensemble
│   ├── evaluate.py        # ngưỡng tại 1% FPR, recall, PR-AUC
│   ├── train.py           # huấn luyện và lưu mô hình dùng thật
│   ├── predict.py         # chấm điểm URL và giải thích bằng SHAP
│   └── config.py          # đường dẫn, seed, FPR mục tiêu
├── api/                   # ứng dụng FastAPI, allowlist, trang demo
├── extension/             # extension Chrome
├── demo/                  # demo Streamlit
├── scripts/               # thu thập URL an toàn từ Common Crawl
├── notebooks/             # khám phá dữ liệu
├── reports/               # kết quả và báo cáo dữ liệu
├── tests/                 # test pytest
├── Dockerfile             # image của API
└── Makefile               # data, evaluate, train, serve, test, lint, docker
```

## Giới hạn

**Mục đích sử dụng:** cảnh báo sớm mà người dùng có thể bỏ qua, không phải lớp bảo vệ duy nhất.

- **Dịch vụ dùng chung:** chỉ nhìn URL thì không phân biệt được form giả với form thật trên `docs.google.com`.
- **Ít mẫu hosting:** nền tảng có ít ví dụ an toàn, như `github.io`, vẫn có thể bị báo nhầm.
- **Trang đăng nhập:** dữ liệu an toàn có ít trang đăng nhập thật, nên trang đăng nhập của site ngoài allowlist vẫn có thể bị báo nhầm.
- **Link rút gọn:** không được mở rộng; API trả về `unknown`.
- **Dữ liệu thay đổi:** phishing đổi nhanh, nên cần huấn luyện lại định kỳ với dữ liệu PhishTank mới.
- **Quyền riêng tư:** extension gửi mỗi URL đã truy cập tới API, nên hãy chạy API trên máy hoặc tự host.

## Giấy phép

Mã nguồn: [MIT](LICENSE). Dữ liệu: [PhishTank](https://phishtank.org/developer_info.php) và [Common Crawl](https://commoncrawl.org/terms-of-use), theo điều khoản riêng của từng nguồn; file gốc không đi kèm repo.
