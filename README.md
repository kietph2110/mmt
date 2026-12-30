# Mô phỏng định tuyến

Nhóm 10 - Đề tài 07

Chương trình mô phỏng mạng chạy theo từng round. Theo lịch đặt trước, các sự kiện link failure, link recovery hoặc đổi link cost sẽ được áp dụng vào topology. Trong lúc chạy, chương trình đếm số update message mà các node gửi cho nhau, đếm số entry trong các message đó, và đo convergence time (tính bằng số round) sau mỗi sự kiện.

## Cài đặt và chạy

Cần Python 3.10 trở lên (nhóm chạy bằng Python 3.12). Các thư viện dùng ngoài thư viện chuẩn là pytest, matplotlib, networkx và pandas. Lần chạy kiểm tra gần nhất dùng pytest 9.2.0, matplotlib 3.11.2, networkx 3.7 và pandas 3.1.2. Mở terminal tại thư mục dự án. Chạy lần lượt các lệnh để tạo môi trường ảo, cài thư viện, chạy kiểm thử và tạo hình.

Với GNU Make, tạo môi trường ảo `.venv` bằng lệnh sau.

```sh
make venv
```

Sau khi chạy `make venv`, tiếp tục từ dòng thứ hai trong khối lệnh tương ứng với hệ điều hành.

**Windows PowerShell**

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install pytest matplotlib networkx pandas
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m plots.draw_topologies
```

**Linux hoặc macOS**

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install pytest matplotlib networkx pandas
python -m pytest -q
python -m plots.draw_topologies
```

Nếu các bài kiểm thử đều đạt, kết quả sẽ hiện số bài kèm chữ `passed`.

## Hình cho báo cáo

Lệnh chạy `plots.draw_topologies` tạo ba file PDF vector cho mục 3.5 trong thư mục `plots/figures/`.

- Chuỗi A–B–C với liên kết B–C bị đứt. [chain.pdf](plots/figures/chain.pdf)
- Vòng ba node với liên kết B–C bị đứt. [triangle.pdf](plots/figures/triangle.pdf)
- Topology ngẫu nhiên liên thông có 8 node, trung bình 3 liên kết mỗi node và chi phí từ 1 đến 10. Dùng seed 7 để tạo lại cùng topology. [random-seed-7.pdf](plots/figures/random-seed-7.pdf)

Thêm `--output-dir` kèm đường dẫn để lưu hình vào thư mục khác.

## Chạy thí nghiệm S1–S3

Sau khi cài môi trường như trên, chạy từ thư mục gốc của dự án.

```sh
python -m src.runner
python -m plots.experiment_plots
```

- `src.runner` đọc các file `configs/s1.json`, `configs/s2.json`, `configs/s3.json`, chạy DV và LS trên cùng topology, cùng sự kiện và cùng seed (20 seed cho mỗi cấu hình). Kết quả ghi vào `results/experiments_s1_s3.csv`.
- `plots.experiment_plots` đọc file CSV trên, ghi bảng tóm tắt trung bình và độ lệch chuẩn vào `results/summary_s1_s3.csv`, rồi lưu hình S1, S2, S3 (PDF và PNG) vào `plots/figures/`. Hai hình `s1-cost-hops` và `s2-cost-hops` vẽ thêm chi phí và số chặng trung bình của tuyến.
- `src.runner` nhận `--config <file hoặc thư mục>` và `--output <file csv>`. `plots.experiment_plots` nhận `--input <file csv>` và `--output-dir <thư mục>`. Dùng các tùy chọn này để chạy thử một kịch bản nhỏ mà không ghi đè kết quả đã có.

Để kiểm tra kết quả tái lập được, chạy cùng một cấu hình hai lần rồi so hai file CSV.

```sh
python -m src.runner --config configs/s2.json --output check1.csv
python -m src.runner --config configs/s2.json --output check2.csv
cmp check1.csv check2.csv && echo "Khớp từng byte"
```

Trên Windows PowerShell, dùng `fc.exe /b check1.csv check2.csv` thay cho `cmp`.

## Kịch bản S4 — Count-to-infinity

Sau khi kích hoạt môi trường ảo, chạy hai lệnh sau từ thư mục gốc của dự án.

```sh
python -m src.s4
python -m plots.s4_plots
```

- `src.s4` ghi hai file vào `results/`. `s4_rounds.csv` chứa chi phí và next hop của từng node theo từng round. `s4_summary.csv` chứa số round hội tụ, số message, số entry và số round có vòng lặp của từng lượt chạy. Lệnh cũng in bảng tóm tắt ra màn hình.
- `plots.s4_plots` đọc hai file CSV trên rồi lưu ba PDF vào `plots/figures/`, nên cần chạy `src.s4` trước. `s4-chain-cost.pdf` so sánh chi phí từ A và B đến C khi tắt và bật triggered update. `s4-loop-cost.pdf` minh họa vòng ba node. `s4-summary.pdf` so sánh DV và LS với cùng ngưỡng ổn định `2T` tại `T=3`.

`src.s4` nhận `--output-dir <thư_mục>` để ghi CSV vào thư mục khác. `plots.s4_plots` nhận `--input-dir <thư_mục>` để đọc CSV từ thư mục khác và `--output-dir <thư_mục>` để lưu hình vào thư mục khác.

## Web mô phỏng

Trang `docs/index.html` đặt hai giao thức cạnh nhau, chạy cùng đồ thị và cùng sự kiện, hiện số vòng và số message hội tụ của từng bên. Dữ liệu trong trang là kết quả chạy bộ mô phỏng của nhóm, ghi lại và phát lại trên trình duyệt. Xem trực tuyến tại https://kietph2110.github.io/mmt/ hoặc mở file `docs/index.html` bằng Chrome hoặc Edge (không cần mạng).

## Cấu trúc thư mục

```text
.
├── src/
│   ├── core.py                     # Chạy mô phỏng theo round, xử lý sự kiện và đo hội tụ
│   ├── dv.py                       # Distance Vector, split horizon, poison reverse, triggered update
│   ├── ls.py                       # Link State: LSA, flooding, LSDB và Dijkstra
│   ├── runner.py                   # Đọc configs/, chạy S1–S3 và ghi CSV
│   ├── s4.py                       # Kịch bản S4 count-to-infinity, ghi CSV theo round
│   ├── topology.py                 # Tạo topology dạng chuỗi, tam giác và ngẫu nhiên
│   └── truth.py                    # Đáp án Dijkstra bằng networkx để kiểm tra bảng định tuyến
├── configs/
│   ├── s1.json                     # S1: hội tụ ban đầu theo số node và kiểu chi phí
│   ├── s2.json                     # S2: đứt và nối k liên kết
│   ├── s3.json                     # S3: chu kỳ cập nhật T
│   └── s4.json                     # S4: count-to-infinity
├── results/
│   ├── experiments_s1_s3.csv       # Kết quả từng lượt chạy S1–S3
│   ├── summary_s1_s3.csv           # Trung bình và độ lệch chuẩn theo cấu hình
│   ├── s4_rounds.csv               # S4: chi phí và next hop theo từng round
│   └── s4_summary.csv              # S4: số round, message, entry và vòng lặp
├── plots/
│   ├── draw_topologies.py          # Tạo các hình PDF cho mục 3.5
│   ├── experiment_plots.py         # Vẽ hình S1–S3 từ CSV trong results/
│   ├── s4_plots.py                 # Vẽ hình S4 từ CSV trong results/
│   └── figures/                    # Hình PDF và PNG do các script trên tạo ra
├── report/
│   └── BaoCao_Nhom10_D07.pdf       # Báo cáo
├── demo/
│   └── README.md                   # Nơi để video và minh chứng chạy thử
├── tests/
│   ├── conftest.py                 # Fixture topology 5 node dùng chung
│   ├── test_core.py                # Kiểm thử giao diện node và giao thông điệp
│   ├── test_dv.py                  # Kiểm thử DV, đối chiếu Dijkstra và tích hợp DV–LS
│   ├── test_integration.py         # 100 topology ngẫu nhiên, so DV và LS với Dijkstra
│   ├── test_ls.py                  # Kiểm thử LSA, flooding, LSDB và đồng bộ khi nối link
│   ├── test_runner.py              # Kiểm thử runner và lệnh vẽ hình S1–S3
│   ├── test_s4.py                  # Kiểm thử count-to-infinity và file CSV của S4
│   ├── test_s4_plots.py            # Kiểm thử lệnh và nội dung hình S4
│   ├── test_simulator_events.py    # Kiểm thử sự kiện liên kết, bộ đếm và hội tụ
│   ├── test_topology.py            # Kiểm thử các dạng topology và khả năng tái tạo theo seed
│   └── test_topology_figures.py    # Kiểm tra lệnh tạo đủ ba tệp PDF
├── .gitignore                      # Quy định các tệp Git bỏ qua
├── AGENT.md                        # Quy ước kỹ thuật và phân công của nhóm
├── Makefile                        # Lệnh make venv để tạo môi trường ảo
├── plan.md                         # Kế hoạch và tiến độ từng nhiệm vụ
├── pytest.ini                      # Cấu hình đường dẫn import khi chạy pytest
└── README.md                       # Hướng dẫn cài đặt và chạy dự án
```
