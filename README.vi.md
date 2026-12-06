<!--
SPDX-FileCopyrightText: The Clew Authors
SPDX-License-Identifier: Apache-2.0
-->

# Clew

[English](README.md) | **Tiếng Việt**

> *clew*: cuộn chỉ Ariadne trao cho Theseus để tìm đường ra khỏi mê cung, cũng là
> gốc của từ *clue* (manh mối).

Hệ điều hành số của một công ty suất ăn nấu cho bếp ăn trường học và nhà máy.
Khi có trẻ bị đau bụng, Clew lần theo sợi chỉ từ **mẻ nấu** về lô nguyên liệu và
nhà cung cấp, rồi khóa số thức ăn đó ở **mọi** điểm giao trong chưa tới một giây.

- **Poka-yoke (chống sai) thay vì giấy tờ:** bước sai không làm được, chứ không
  chỉ bị ghi lại. Chứng nhận an toàn thực phẩm của nhà cung cấp hết hạn, hàng
  lạnh nhận vào quá ấm, mẻ nấu chưa đủ nhiệt độ lõi, thiếu mẫu lưu hay thiếu
  biểu mẫu kiểm tra: thao tác đều bị chặn, kèm lý do và căn cứ của ngưỡng.
- **Truy vết và khóa:** một đồ thị nguồn gốc duy nhất (lô → mẻ nấu → mẻ trung
  gian, ví dụ nồi nước dùng → chuyến xe → điểm giao). Lệnh khóa giữ lại mọi xe
  chưa đi trong cùng một giao dịch cơ sở dữ liệu, gửi thông báo thu hồi cho suất ăn đã giao, và
  sự cố chỉ đóng được khi có người thứ hai duyệt.
- **Lõi headless:** Keycloak (đăng nhập một lần), Apache APISIX (cổng API),
  PostgreSQL + SeaweedFS (dữ liệu có cấu trúc và tệp), Flowable (quy trình). Ứng
  dụng web, công cụ dòng lệnh và bộ giả lập cảm biến đều dùng chung một API qua
  cổng.

Các bước trong bếp đi theo biểu mẫu kiểm thực ba bước và lưu mẫu thức ăn
(Quyết định 1246/QĐ-BYT): Mẫu 1 khi nhận hàng, Mẫu 2 khi nấu, Mẫu 3 trước khi
xuất suất ăn, mẫu lưu giữ 24 giờ.

## Clew đáp ứng đề thi như thế nào (OLP PMNM 2026, DX-OS Open-Core)

| Yêu cầu | Trong Clew |
|---|---|
| Tầng 1: lõi headless gồm SSO, cổng API, dữ liệu có cấu trúc và phi cấu trúc, quy trình | Keycloak, Apache APISIX, PostgreSQL + SeaweedFS, Flowable REST; khởi động bằng `make init` và một lệnh `docker compose up` |
| Tầng 1: giao diện quản trị cho quản trị viên hệ thống | Mặt phẳng quản trị: Keycloak admin console, trang quản trị lõi `/admin`, giao diện SeaweedFS khi bảo trì ([admin-guide.md](docs/admin-guide.md)) |
| Tầng 2: ít nhất một ứng dụng có giao diện trong một không gian H-P-D-I | Không gian **[P] Process**: nhận hàng, nấu, lưu mẫu, xuất hàng và thu hồi khi có sự cố chạy thành luồng tự động có hàng rào **poka-yoke**, nên bước sai không làm được. Ứng dụng web (`/ops`, `/portal`) và CLI |
| Nguồn mở | Apache-2.0, tuân thủ REUSE, mọi thư viện phụ thuộc đều được khai báo với giấy phép OSI ([license-declaration.md](docs/license-declaration.md)) |

Các nguyên lý thiết kế (định hướng của Ban tổ chức; chúng tôi làm những nguyên lý
mà bài toán này cần):

- **(ii) IT/OT:** bộ giả lập cảm biến (OT) gửi nhiệt độ tủ lạnh; nhiều lần đo
  liên tiếp vượt ngưỡng sẽ mở quy trình `cold-chain-alert` cho bộ phận QA (IT).
- **(iii) Quản trị dữ liệu:** một đồ thị nguồn gốc từ nhà cung cấp tới điểm giao,
  chuỗi băm kiểm toán phát hiện được chỉnh sửa, mọi lần poka-yoke chặn đều được
  ghi lại cùng quy tắc đã chặn.
- **(iv) Zero trust + GitOps:** JWT được kiểm tra ở cổng và kiểm tra lại trong
  API, mọi route mặc định từ chối, tệp tải lên được kiểm tra theo nội dung; route
  của cổng, realm và quy trình nằm trong Git, container tự khởi động lại khi dừng.
- **(i) Dữ liệu nóng/lạnh:** chưa làm (ở quy mô này một cơ sở dữ liệu PostgreSQL
  là đủ); nằm trong lộ trình.

Toàn bộ dữ liệu trong repo là **dữ liệu giả** (tên có gắn chữ DEMO).

## Chạy nhanh

Cần có: Docker với Compose v2 (trên Mac Apple Silicon: Colima với RAM ≥ 6 GB; hãy
clone repo vào bên trong thư mục home, vì mặc định Colima chỉ chia sẻ thư mục đó
với máy ảo), GNU Make, Bash, curl, jq. Đã chạy thử trên macOS và Linux (CI chạy trên
Ubuntu 24.04); trên Windows, xem mục [Windows (WSL 2)](#windows-wsl-2).

```bash
make init                   # tạo .env với mật khẩu ngẫu nhiên (không bao giờ commit)
docker compose up -d --wait # build, migrate, nạp dữ liệu; lần đầu mất vài phút
```

Mở <http://localhost:9080> (chỉ nghe trên 127.0.0.1).

| Đường dẫn | Dịch vụ |
|-----------|---------|
| `/`       | Ứng dụng web: `/ops` cho nhân viên (máy tính bảng), `/portal` cho khách hàng (điện thoại), `/admin` cho quản trị viên hệ thống |
| `/api/*`  | Clew API (JWT kiểm tra ở cổng và kiểm tra lại trong API) |
| `/auth/*` | Chỉ các endpoint đăng nhập, token, device và discovery của Keycloak |

Tài khoản demo (mật khẩu là giá trị `DEMO_USER_PASSWORD` trong file `.env` của bạn):

| Tên đăng nhập | Vai trò |
|---|---|
| `procurement-mai` | Nhận hàng |
| `chef-hung` | Nấu, chuyến xe |
| `qa-lan` | Chất lượng: mẫu lưu, kiểm tra, sự cố |
| `approver-ha` | Người duyệt thứ hai (đóng sự cố hai người) |
| `driver-tuan` | Xuất hàng |
| `cskh-thu` | Chăm sóc khách hàng: phản ánh |
| `director-nam` | Giám đốc |
| `truong-a`, `truong-b`, `truong-c`, `nha-may-x` | Nhân viên phía khách hàng (trường học, nhà máy) |
| `sysadmin-khoa` | Quản trị hệ thống (tầng 1): trang quản trị lõi và Keycloak admin console (không có quyền mạo danh người dùng), không xem được dữ liệu nghiệp vụ |

Mặt phẳng quản trị (tầng 1, cũng chỉ nghe trên 127.0.0.1; xem [admin-guide.md](docs/admin-guide.md)):

| URL | Giao diện quản trị |
|---|---|
| <http://localhost:9080/admin> | Quản trị lõi Clew: tình trạng từng dịch vụ lõi, quy trình Flowable và chạy lại job lỗi, outbox, route của cổng |
| <http://localhost:9081/auth/admin/clew/console/> | Keycloak admin console: người dùng, vai trò, tổ chức khách hàng, client, phiên đăng nhập |
| <http://localhost:9333/>, <http://localhost:8888/> | Giao diện master và trình duyệt tệp của SeaweedFS, chỉ để bảo trì (`make admin-tools-open` / `make admin-tools-close`) |

Làm mới dữ liệu demo cho "hôm nay" bất cứ lúc nào:

```bash
make demo-reset                           # hôm qua đã giao xong, bữa trưa hôm nay sẵn sàng xuất
scripts/demo-reset.sh baseline,outbreak   # thêm hai phản ánh về bữa trưa hôm qua
```

### Windows (WSL 2)

Chạy đúng các lệnh trên bên trong WSL 2, không chạy trong PowerShell:

1. Mở PowerShell bằng quyền quản trị, chạy `wsl --install -d Ubuntu`, rồi khởi động lại máy.
2. Cài Docker Desktop, giữ engine WSL 2, và bật
   *Settings → Resources → WSL integration* cho Ubuntu.
3. Trong cửa sổ Ubuntu: `sudo apt-get update && sudo apt-get install -y make jq curl git`.
4. Clone vào thư mục home của Linux (`cd ~ && git clone https://github.com/clew-os/clew.git`),
   không clone vào `/mnt/c/...`: file nằm trên ổ Windows gắn vào container rất chậm.
5. Chạy `make init` và `docker compose up -d --wait` như trên, rồi mở
   <http://localhost:9080> bằng trình duyệt trên Windows.

Mặc định WSL chỉ được dùng một nửa RAM của máy; cả hệ thống cần khoảng 4 GB.
Muốn có bản nháp báo cáo do AI viết: cài Ollama cho Windows rồi chạy
`ollama pull qwen3:4b-q4_K_M` trong PowerShell, thay cho `scripts/ai-up.sh`.

## Dòng lệnh

```bash
uv tool install ./cli
clew login                                     # đăng nhập bằng device flow trên trình duyệt, chỉ nhân viên
clew trace lot LOT-20261008-XUONG-LON -d forward
clew shipments list --status held
clew drill run lot LOT-20261008-XUONG-LON      # diễn tập thu hồi, chạy thử không ghi
```

## Thành phần tùy chọn

- **Cảm biến:** `cd tools/sensor-simulator && uv run simulate_fridge.py --asset TU-MAU-01 --mode breach`
  (cần `SENSOR_GATEWAY_CLIENT_SECRET` trong `.env`).
- **AI chạy trên máy:** `scripts/ai-up.sh` chạy Ollama với Qwen3-4B trên máy. Cùng một mô hình
  giúp ở ba chỗ, lúc nào cũng chỉ là bản nháp để người kiểm tra; dữ kiện và con số lấy từ cơ sở
  dữ liệu, và code loại câu trả lời nêu mã hay con số không có trong dữ kiện:
  - báo cáo sự cố: mô hình chỉ viết phần tóm tắt và gợi ý việc cần làm;
  - "AI điền sẵn": dán tin nhắn của trường (Zalo, ghi chú cuộc gọi), form phản ánh được điền sẵn;
    từng ô được đối chiếu với điểm giao, ngày, bữa thật, và tin nhắn gốc giữ làm mô tả;
  - lời nhắn riêng cho từng khách có thông báo: bữa nào, món gì, bao nhiêu suất, đã giao (bếp sẽ
    thu hồi) hay đang giữ tại bếp, và khách cần làm gì; chỉ hiện dưới thông báo của khách đó sau
    khi QA duyệt.
  Không có mô hình thì mọi thứ vẫn chạy: văn bản dùng mẫu cố định, form thì điền tay.

## Tài liệu

Tài liệu chi tiết viết bằng tiếng Anh.

| Tài liệu | Nội dung |
|---|---|
| [architecture.md](docs/architecture.md) | Các tầng, luồng dữ liệu, mô hình định danh |
| [domain-model.md](docs/domain-model.md) | Thực thể, view nguồn gốc, dữ liệu demo |
| [poka-yoke-rules.md](docs/poka-yoke-rules.md) | Mọi quy tắc chặn, mã lý do và căn cứ của từng ngưỡng |
| [bpmn.md](docs/bpmn.md) | Hai quy trình (thu hồi khi có sự cố, cảnh báo chuỗi lạnh) |
| [api.md](docs/api.md) | Xác thực, phân quyền, lỗi, các endpoint |
| [deployment.md](docs/deployment.md) | Cấu hình, vận hành, kiểm tra trên máy sạch |
| [admin-guide.md](docs/admin-guide.md) | Quản trị lõi headless (tầng 1) |
| [performance.md](docs/performance.md) | Đo độ trễ thu hồi và hành vi khi Flowable ngừng chạy |
| [demo-guide.md](docs/demo-guide.md) | Kịch bản demo 15 phút |
| [license-policy.md](docs/license-policy.md), [license-declaration.md](docs/license-declaration.md) | Giấy phép |

## Phát triển

```bash
make lint                # ruff + reuse
make test                # unit test của API
make test-integration    # dựng stack với cổng dev và chạy integration test
npm ci && npm run typecheck && npm test && npm run build   # ứng dụng web
make licenses            # sinh lại bảng khai báo giấy phép (báo lỗi nếu có giấy phép ngoài danh sách cho phép)
```

Cài đặt và kiểm tra cho từng dự án con: [CONTRIBUTING.md](CONTRIBUTING.md).

Build từ mã nguồn: image API, worker và web được build từ repo này
(`services/api`, `infra/web`); Keycloak là image chính thức `quay.io/keycloak`
26.8, build lại trên máy với cấu hình của chúng tôi (`infra/keycloak`); các dịch
vụ còn lại được kéo theo tag từ nhà phát hành (xem `compose.yaml`).

## Báo lỗi và góp ý

Mở issue tại <https://github.com/clew-os/clew/issues>, viết bằng tiếng Việt hay
tiếng Anh đều được. Lịch sử thay đổi: [CHANGELOG.md](CHANGELOG.md).

## Giấy phép

Apache-2.0, xem [LICENSE](LICENSE). Mọi tệp đều có header SPDX và `reuse lint`
chạy qua. Danh sách người đóng góp nằm trong [AUTHORS](AUTHORS).
