# Phishing URL Detector

**Cảnh báo link lừa đảo chỉ từ URL, trước khi trang kịp tải**<br>
Mô hình scikit-learn + XGBoost chạy sau FastAPI và một extension Chrome, được đánh giá đúng như khi dùng thật: trên phishing mới hơn, từ tên miền chưa gặp, tại mức báo nhầm cố định 1%.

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
    <td><h3>1,3%</h3>link an toàn bị báo nhầm tại ngưỡng đó</td>
    <td><h3>0,949</h3>PR-AUC trên cùng tập test</td>
    <td><h3>~2 ms</h3>mỗi URL trên CPU, mô hình 5,6 MB</td>
    <td><h3>99,6k</h3>URL từ PhishTank và Common Crawl</td>
  </tr>
</table>

## Nội dung

- [Bài toán](#bài-toán)
- [Kiến trúc](#kiến-trúc)
- [Kết quả](#kết-quả)
- [Chạy nhanh](#chạy-nhanh)
- [Cách chạy từng phần](#cách-chạy-từng-phần)
- [Cấu trúc thư mục](#cấu-trúc-thư-mục)
- [Phạm vi sử dụng và giới hạn](#phạm-vi-sử-dụng-và-giới-hạn)

## Bài toán

Phần lớn trang lừa đảo chỉ tồn tại vài giờ đến vài ngày, nên danh sách chặn thường đến muộn. Một mô hình chỉ đọc URL có thể cảnh báo trước khi trang tải, mà không cần gửi nội dung trang đi đâu. Phần khó không nằm ở việc huấn luyện, mà ở chỗ làm cho con số có ý nghĩa: các bộ dữ liệu URL phishing công khai chứa nhiều "lối tắt" giúp mô hình đạt trên 90% mà không học được gì hữu ích.

| Thách thức | Cách dự án xử lý |
|---|---|
| **Dữ liệu lộ nhãn.** Mọi URL hợp lệ trong danh sách công khai bị viết lại thành `https://www.<host>`, và link rút gọn chỉ có ở phía phishing. Một luật một dòng ("là phishing nếu không bắt đầu bằng `https://www.`") đạt 93% | Mọi URL được chuẩn hoá (bỏ scheme và `www.`), bỏ link rút gọn và bản trùng. Khi đó luật trên chỉ còn 60%, đúng bằng tỉ lệ lớp đa số, tức không còn lối tắt. Xem [`notebooks/01_data_audit.ipynb`](notebooks/01_data_audit.ipynb) |
| **Chia ngẫu nhiên thưởng cho việc nhớ tên miền.** `docs.google.com` hay `bit.ly` có thể nằm ở cả train lẫn test | Ba cách chia: ngẫu nhiên, theo tên miền đăng ký (dùng public suffix list, gồm cả hậu tố riêng) và theo thời gian (30% PhishTank mới nhất làm test, không tên miền nào ở cả hai phía). Cách chia theo thời gian là con số chính |
| **Cảnh báo trên trình duyệt phải hiếm khi báo nhầm** | Ngưỡng được chọn trên tập validation sao cho 1% URL hợp lệ bị báo, và các mô hình được so sánh bằng recall tại điểm đó, không phải accuracy |
| **Hosting miễn phí bị coi là lừa đảo.** `web.app`, `vercel.app`, `streamlit.app` gần như chỉ có trong danh sách phishing nên mọi trang trên đó đều bị chặn | Thu thập 5.321 URL hợp lệ mới từ Common Crawl, 4.397 trong số đó trên 28 nền tảng hosting, và gán trọng số theo nền tảng khi huấn luyện |
| **Huấn luyện và triển khai dễ lệch nhau** | Một file `features.py` dùng chung cho huấn luyện, API và demo, phiên bản đặc trưng lưu trong mô hình; có test hồi quy cho đặc trưng link rút gọn |
| **Mô hình phải nạp được trên mọi máy** | Phần XGBoost được lưu dạng JSON (không phụ thuộc hệ điều hành hay phiên bản); Docker image dùng bản XGBoost chỉ cho CPU |

## Kiến trúc

<img src=".github/assets/architecture.png" alt="Luồng huấn luyện và luồng phục vụ" width="100%">

| Công cụ | Vai trò |
|---|---|
| **scikit-learn** | TF-IDF trên n-gram ký tự 3-5 + logistic regression, pipeline, chia nhóm, đánh giá |
| **XGBoost** | Cây tăng cường trên 26 đặc trưng URL tự thiết kế; đóng góp SHAP tạo ra lý do hiển thị cho người dùng |
| **tld** (public suffix list) | Tên miền đăng ký và hậu tố, dùng cho đặc trưng, cách chia theo tên miền và allowlist |
| **Common Crawl + Tranco** | Nguồn URL hợp lệ hiện tại, gồm cả trang trên nền tảng hosting ([`scripts/fetch_legit_urls.py`](scripts/fetch_legit_urls.py)) |
| **FastAPI + Docker** | Endpoint `/predict` có allowlist, luật link rút gọn và lý do; image gọn với XGBoost bản CPU |
| **Extension Chrome (Manifest V3)** | Kiểm tra mỗi lần chuyển trang, chuyển sang trang cảnh báo, ghi nhớ "Continue anyway" và "Always trust this site" |
| **Streamlit** | Demo web công khai, nạp mô hình từ Release |
| **pytest + ruff + GitHub Actions** | 25 test và lint mỗi lần push |

## Kết quả

Tập test của **cách chia theo thời gian**: mô hình học trên các URL PhishTank cũ hơn và được kiểm tra trên 30% mới nhất, không tên miền nào nằm ở cả hai phía. Ngưỡng của mỗi mô hình được chọn trên tập validation tại FPR 1%.

| Mô hình | PR-AUC | Recall | Tỉ lệ báo nhầm | Precision |
|---|---:|---:|---:|---:|
| Logistic regression, 26 đặc trưng | 0,764 | 0,273 | 1,7% | 0,922 |
| XGBoost, 12 đặc trưng cơ bản | 0,860 | 0,436 | 2,1% | 0,936 |
| XGBoost, 26 đặc trưng | 0,910 | 0,532 | 1,3% | 0,968 |
| TF-IDF n-gram ký tự 3-5 + logistic regression | 0,931 | 0,601 | 1,5% | 0,967 |
| **Ensemble: trung bình TF-IDF và XGBoost (dùng để phục vụ)** | **0,949** | **0,629** | **1,3%** | **0,973** |

<img src=".github/assets/results.png" alt="Recall tại FPR 1% cho từng mô hình và cách chia" width="100%">

**Các con số cho thấy gì**

- **Chia ngẫu nhiên đánh giá quá cao mô hình.** TF-IDF bắt được 92% phishing khi chia ngẫu nhiên, nhưng chỉ 60% với phishing mới từ tên miền chưa gặp. Nếu chỉ báo cáo cách chia ngẫu nhiên thì một phần ba số ca bỏ sót bị che mất.
- **Hai họ mô hình sai theo kiểu khác nhau.** N-gram ký tự nhận ra từ ngữ và đường dẫn giả mạo; đặc trưng tự thiết kế nhận ra cấu trúc (host là IP, tên thương hiệu nằm ngoài tên miền thật, TLD đáng ngờ). Lấy trung bình cho recall cao nhất với phishing mới, nên ensemble được dùng để phục vụ.
- **Đặc trưng tốt quan trọng hơn mô hình.** XGBoost tăng từ 0,44 lên 0,53 recall khi mở rộng từ 12 đặc trưng cơ bản lên 26.

<details>
<summary><b>Cách đo</b></summary>

- Dữ liệu sau khi làm sạch: 39.603 URL phishing (PhishTank, bản 14/10/2025) và 60.000 URL hợp lệ (54.679 từ một danh sách công khai cũ, 5.321 từ Common Crawl), 42.284 tên miền đăng ký.
- Chia theo tên miền: `GroupShuffleSplit` trên tên miền đăng ký. Chia theo thời gian: phishing xếp theo thời điểm gửi, 30% mới nhất vào test; URL hợp lệ chia theo tên miền; dòng train có tên miền nằm trong test bị loại.
- Ngưỡng: mỗi mô hình học trên 80% dữ liệu train, ngưỡng được chọn trên 20% còn lại (tên miền chưa gặp khi học) tại FPR 1%. Vì vậy FPR trên tập test gần 1% chứ không đúng bằng 1%.
- Toàn bộ cách chia và mô hình: [`reports/results.md`](reports/results.md). Số liệu dữ liệu: [`reports/data_report.json`](reports/data_report.json).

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

Sau đó mở `chrome://extensions`, bật Developer mode, chọn *Load unpacked* và trỏ tới thư mục `extension/`.

## Cách chạy từng phần

| Phần | Lệnh | Kết quả |
|---|---|---|
| 1. Thu thập URL hợp lệ (không bắt buộc) | `make legit` | `data/raw/legit_urls_cc.csv` từ Tranco và Common Crawl (chậm, nên chạy trên Colab) |
| 2. Tạo bộ dữ liệu | `make data` | `data/processed/urls.parquet` đã làm sạch và `reports/data_report.json` |
| 3. So sánh mô hình | `make evaluate` | 6 mô hình x 3 cách chia trong `reports/results.md` và `results.json` |
| 4. Huấn luyện mô hình phục vụ | `make train` | `models/phish_model.joblib` và `models/model_card.json` |
| 5. API | `make serve` | FastAPI tại http://127.0.0.1:8000, tài liệu ở `/docs` |
| 6. API bằng Docker | `make docker` · `docker run -p 8000:8000 phishing-url-detector` | Cùng API; tự tải mô hình từ Release nếu `models/` chưa có |
| 7. Extension Chrome | *Load unpacked* → `extension/` | Trang cảnh báo cho link lừa đảo; địa chỉ API đổi ở trang Options |
| 8. Demo web | `streamlit run demo/streamlit_app.py` | Bản demo trực tuyến, chạy trên máy |
| 9. Test / lint | `make test` · `make lint` | 25 test · ruff |

Bước 2 đến 4 cần các file CSV gốc trong `data/raw/`; nguồn dữ liệu ghi trong [`data/raw/README.md`](data/raw/README.md).

<details>
<summary><b>Kết quả trả về của API</b></summary>

| Trường | Ý nghĩa |
|---|---|
| `label` | `phishing`, `legitimate` hoặc `unknown` (link rút gọn: địa chỉ thật bị ẩn) |
| `probability` | Điểm của mô hình từ 0 đến 1; `null` khi tên miền nằm trong allowlist |
| `threshold` | Ngưỡng điểm mà trên đó URL bị gắn nhãn phishing |
| `reasons` | Tối đa 3 đặc trưng đẩy điểm lên nhiều nhất, viết bằng lời |
| `source` | `model`, `allowlist` hoặc `rule` |

</details>

## Cấu trúc thư mục

```text
phishing-url-detector/
├── src/phishdet/
│   ├── features.py        # chuẩn hoá URL, 26 đặc trưng, dùng chung cho huấn luyện và phục vụ
│   ├── data.py            # nạp, làm sạch, kiểm tra, gắn nền tảng; chia ngẫu nhiên / tên miền / thời gian
│   ├── models.py          # luật kiểm tra rò rỉ, logistic regression, XGBoost, TF-IDF, ensemble
│   ├── evaluate.py        # ngưỡng tại FPR 1%, recall, PR-AUC cho mọi mô hình và cách chia
│   ├── train.py           # huấn luyện mô hình phục vụ, ghi bundle và model card
│   ├── predict.py         # nạp bundle, chấm URL, giải thích bằng đóng góp SHAP
│   └── config.py          # đường dẫn, seed, FPR mục tiêu
├── api/
│   ├── main.py            # FastAPI: /predict, /health, trang demo
│   ├── allowlist.txt      # tên miền phổ biến, bỏ qua mô hình
│   └── static/            # trang demo phục vụ tại /
├── extension/             # extension Chrome: kiểm tra nền, trang cảnh báo, trang Options
├── demo/                  # demo web Streamlit (bản trực tuyến)
├── scripts/
│   └── fetch_legit_urls.py  # URL hợp lệ từ Tranco + Common Crawl
├── notebooks/
│   └── 01_data_audit.ipynb  # lối tắt trong dữ liệu gốc, nền tảng hosting, so sánh cách chia
├── reports/               # results.md / .json, data_report.json
├── tests/                 # 25 test pytest: đặc trưng, cách chia, mô hình, API
├── data/raw/              # mô tả nguồn dữ liệu (không commit file CSV)
├── Dockerfile             # image API, XGBoost bản CPU
├── Makefile               # data, evaluate, train, serve, test, lint, docker
└── .github/               # CI, hình ảnh README
```

## Phạm vi sử dụng và giới hạn

**Dùng cho:** cảnh báo ban đầu với link mở trên trình duyệt hoặc dán vào khung chat, nơi người dùng có thể bỏ qua cảnh báo nhầm. **Không dùng** làm lớp bảo vệ duy nhất, hay để tự động chặn trang mà không có cách đi tiếp.

- Chỉ dựa vào URL thì không phân biệt được form lừa đảo với form thật trên dịch vụ dùng chung như `docs.google.com`, `sites.google.com`; cần thêm nội dung trang hoặc dữ liệu uy tín.
- Phần lớn URL hợp lệ vẫn đến từ danh sách cũ, mẫu Common Crawl còn nhỏ (khoảng 5 nghìn URL). Nền tảng ít mẫu hợp lệ như `github.io` vẫn có thể bị báo nhầm; nút "Always trust this site" xử lý trường hợp trang cá nhân.
- Link rút gọn không được mở ra; API trả `unknown`.
- Phishing thay đổi nhanh. Cách chia theo thời gian cho thấy hiệu năng giảm từ tấn công cũ sang mới, nên cần huấn luyện lại với dữ liệu PhishTank mới.
- Mọi URL đã mở đều được gửi tới API, nên extension được thiết kế để dùng với API chạy trên máy hoặc tự host.

## Giấy phép

Mã nguồn: [MIT](LICENSE). Dữ liệu: [PhishTank](https://phishtank.org/developer_info.php) và [Common Crawl](https://commoncrawl.org/terms-of-use) theo điều khoản riêng; không kèm file dữ liệu gốc.
