# Build và cài thử Ticket 30

Chạy từ gốc worktree trên PowerShell 7. Dùng AVD riêng hoặc máy thử chưa có ứng dụng. `adb install -r` giữ dữ liệu nếu cài đè bản cùng chữ ký. Đừng chạy bộ kiểm trên điện thoại cá nhân.

## Công cụ

Máy kiểm có Node 24.15, npm 11.12.1, JDK 25.0.2, Docker 29.10.1, uv và Python 3.12. Ban đầu không có Android Studio, SDK, ADB hoặc thiết bị vật lý khả dụng. Dùng CLI trong thư mục riêng theo phê duyệt. Gradle Wrapper 9.8.2 có SHA-256 của bản bin, AGP 9.4.1, platform 37.0 r2, Build Tools 36.0.0, Platform Tools 37.0.3. minSdk 26, compile và target 37. Kiểm thiết bị bằng AVD CTU30 Android 16 API 36 x86_64, WebView 133.0.6943.137, Emulator 37.3.10 và WHPX.

Tham chiếu [Capacitor 9](https://capacitorjs.com/docs/updating/9-0), [AGP 9.4](https://developer.android.com/build/releases/agp-9-4-0-release-notes), [tương thích Gradle và Java](https://docs.gradle.org/current/userguide/compatibility.html) và [tăng tốc giả lập](https://developer.android.com/studio/run/emulator-acceleration). Không cần Gradle toàn cục. Android Studio không tham gia bản build này.

Trên máy đã kiểm, SDK, AVD và cache cùng nằm ở thư mục `../tools` cạnh worktree. Chỉ đặt biến trong cửa sổ PowerShell đang dùng.

```powershell
$toolsRoot = (Resolve-Path ../tools).Path
$env:ANDROID_HOME = "$toolsRoot/sdk"
$env:ANDROID_USER_HOME = "$toolsRoot/android-home"
$env:ANDROID_AVD_HOME = "$toolsRoot/avd"
$env:GRADLE_USER_HOME = "$toolsRoot/gradle"
$env:PATH = "$env:ANDROID_HOME/platform-tools;$env:ANDROID_HOME/emulator;$env:PATH"
$env:ANDROID_ADB_SERVER_PORT = '5057'
$env:ADB_SERVER_SOCKET = 'tcp:localhost:5057'
$env:CAPACITOR_TELEMETRY_DISABLED = '1'
adb -P 5057 start-server
$emulator = "$env:ANDROID_HOME/emulator/emulator.exe"
if (Test-Path "$toolsRoot/review-runtime/emulator/emulator.exe") {
    $emulator = "$toolsRoot/review-runtime/emulator/emulator.exe"
}
Start-Process -FilePath $emulator -ArgumentList '-avd CTU30 -port 5580 -read-only -no-window -no-audio -no-boot-anim -no-snapshot -gpu software -cores 2 -memory 2048 -no-metrics' -WindowStyle Hidden
adb -P 5057 -s emulator-5580 wait-for-device
adb -P 5057 -s emulator-5580 shell getprop sys.boot_completed
```

Chờ giá trị `1`. Nếu AVD đang chạy thì dùng lại, bỏ bước khởi động. Muốn xem trực tiếp thì dùng AVD có cửa sổ hoặc thiết bị thử riêng.

Lượt kiểm cuối trên Windows gặp lỗi nạp DLL khi chạy emulator trực tiếp. Thư mục `review-runtime` chỉ là bản sao emulator riêng trên máy kiểm. Trong bản sao, các DLL kèm emulator từ `lib64` và `lib64/gles_swiftshader` được đặt cạnh QEMU headless trong `qemu/windows-x86_64`. Dùng GPU software và AVD read-only để thay đổi dữ liệu thiết bị chỉ tồn tại trong lần chạy. Không đổi SDK gốc hay PATH hệ thống.

## Chọn Backend

**Máy chủ có chứng chỉ công khai.** Dùng Backend đã có thay đổi Ticket 30. Nhập origin HTTPS đúng tên trên chứng chỉ, không kèm path. Web vẫn cùng nguồn. Trên Android, localhost thuộc thiết bị. Không dùng địa chỉ máy cá nhân trong gói. Không đổi 8443.

**Backend thử cục bộ.** Hai project thử riêng cho hai CA máy chủ. Lần đầu dùng Docker tạo secret ngẫu nhiên, Caddy và cơ sở dữ liệu độc lập. `tests/fakes/compose.yaml` chỉ thay cổng suy luận trong container thử. Không đưa vào APK. Không dùng tài khoản thật. Bỏ lệnh Compose thứ hai khi chạy Backend thường.

```powershell
foreach ($port in 11443,12443) {
    $env:CTU_PORT = "$port"
    $env:COMPOSE_PROJECT_NAME = "ctu30-test-v2-$port"
    $env:CTU_SECRET_DIR = "../.secrets/apk-$port"
    $env:ADMIN_EMAIL = 'admin@example.org'
    $env:VITE_UI_PREVIEW = '0'
    & ./deploy/start.ps1
    docker compose -f deploy/compose.yaml -f tests/fakes/compose.yaml up --detach --wait
    if ($LASTEXITCODE) { throw 'Không thể mở môi trường thử' }
    adb -P 5057 -s emulator-5580 reverse "tcp:$port" "tcp:$port"
}
```

Cài APK rồi chọn `https://localhost:11443` hoặc `https://localhost:12443`. Dùng tài khoản đã cấp ở đúng môi trường đó. Với máy thật qua USB được phép gỡ lỗi, dùng serial máy thay `emulator-5580` cho lệnh cài và [adb reverse](https://developer.android.com/develop/ui/views/layout/webapps/access-local-server). Dùng mạng LAN cần DNS, TLS và tuyến đến Backend phù hợp. Không bỏ xác minh chứng chỉ.

**CA debug.** Nếu tạo lại volume certs hoặc đổi CA thử, cần build lại để cập nhật tin cậy localhost. Việc đổi URL giữa các máy chủ đã được tin cậy không cần build. Chỉ sao chép chứng chỉ gốc công khai của đúng project thử, tuyệt đối không sao chép khóa. Khi không có file PEM này, debug cũng dùng kho CA hệ thống.

```powershell
$raw = 'client/android/app/src/dev/res/raw'
New-Item -ItemType Directory -Force -Path $raw | Out-Null
$roots = foreach ($port in 11443,12443) {
    docker compose -p "ctu30-test-v2-$port" -f deploy/compose.yaml exec -T proxy cat /data/caddy/pki/authorities/local/root.crt
    if ($LASTEXITCODE) { throw 'Không đọc được CA thử' }
}
$roots | Set-Content -Encoding ascii -Path "$raw/ctu_debug_ca.pem"
```

## Tạo APK

```powershell
uv sync --locked
npm.cmd --prefix client ci --no-audit
uv run --locked python src/export_openapi.py
npm.cmd --prefix client run generate
npm.cmd --prefix client run android:sync
Push-Location client/android
try {
    ./gradlew.bat --max-workers=2 :app:assembleDebug :app:assembleDebugAndroidTest :app:testDebugUnitTest :app:lintDebug
} finally {
    Pop-Location
}
```

Ứng dụng và APK kiểm thử là hai gói riêng. Cài thử chỉ cần gói đầu.

```powershell
$apk = 'client/android/app/build/outputs/apk/debug/app-debug.apk'
adb -P 5057 -s emulator-5580 install -r $apk
adb -P 5057 -s emulator-5580 shell am start -W -n vn.edu.ctu.assistant/.MainActivity
```

## Kiểm lặp trên CTU30

Dùng AVD thử sạch với hai stack thử ở trên. [check_apk.py](check_apk.py) tạo tài khoản ngẫu nhiên trong DB dùng một lần, chuyển đầu vào qua stdin tới file riêng của ứng dụng debug. Runner xóa file ngay khi đọc. Không truyền mật khẩu qua tham số dòng lệnh. Không lưu log thô. Các lượt chạy mới bắt đầu ở màn hình cấu hình hoặc đăng nhập.

```powershell
adb -P 5057 -s emulator-5580 install -r client/android/app/build/outputs/apk/androidTest/debug/app-debug-androidTest.apk
$check = '.scratch/ctu-ai-assistant-mvp/evidence/30/check_apk.py'
uv run --locked python $check 11443
uv run --locked python $check 11443 USER --leave
adb -P 5057 -s emulator-5580 shell am force-stop vn.edu.ctu.assistant
adb -P 5057 -s emulator-5580 shell am start -W -n vn.edu.ctu.assistant/.MainActivity
```

Kiểm chat đã khôi phục, mở Lịch sử và chọn lại câu cũ. Lệnh `--leave` cố ý giữ phiên để kiểm đóng tiến trình và đổi máy chủ. Sau đó ngắt tuyến A rồi thử B khi A vẫn còn bản mã.

```powershell
adb -P 5057 -s emulator-5580 reverse --remove tcp:11443
try {
    uv run --locked python $check 12443 LEGAL_OFFICER
} finally {
    adb -P 5057 -s emulator-5580 reverse tcp:11443 tcp:11443
}
```

Kết thúc thử thì dừng đúng hai project bằng `docker compose -p ctu30-test-v2-11443 -f deploy/compose.yaml down` và tương tự cho 12443. Giữ volume certs nếu còn dùng APK debug này. Không dùng lại cơ sở dữ liệu thử cho công việc thật.
