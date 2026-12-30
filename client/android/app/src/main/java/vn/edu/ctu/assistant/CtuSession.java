package vn.edu.ctu.assistant;

import com.getcapacitor.JSObject;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import javax.net.ssl.HttpsURLConnection;
import org.json.JSONObject;

@CapacitorPlugin(name = "CtuSession")
public class CtuSession extends Plugin {
    // Serialize rotation, logout and server changes, even across Activity recreation.
    private static final ExecutorService SESSION = Executors.newSingleThreadExecutor();
    private static final String LOGIN = "/api/v1/auth/login";
    private static final String REFRESH = "/api/v1/auth/refresh";
    private static final String LOGOUT = "/api/v1/auth/logout";
    private static final String KEY = "/api/v1/me/session-key";
    private SessionStore store;

    @Override public void load() {
        store = new SessionStore(getContext());
    }

    @PluginMethod public void current(PluginCall call) {
        SESSION.execute(() -> call.resolve(new JSObject().put("origin", store.origin())));
    }

    @PluginMethod public void select(PluginCall call) {
        SESSION.execute(() -> {
            String origin = call.getString("origin", "");
            try {
                // Probe without credentials before committing a new destination.
                HttpsURLConnection probe = Backend.open(origin, "/api/v1/me");
                try (var deadline = new Backend.Deadline(8000, probe::disconnect)) {
                    probe.setRequestProperty("Origin", Backend.APP_ORIGIN);
                    probe.setRequestProperty("X-CTU-Client", "android");
                    if (!Backend.compatible(probe.getResponseCode(), probe.getContentType(),
                            probe.getHeaderField("X-Request-ID"), probe.getHeaderField("Access-Control-Allow-Origin"))) {
                        throw new IOException();
                    }
                    deadline.check();
                }
            } catch (Exception failure) {
                call.reject("Không thể xác minh máy chủ.");
                return;
            }
            try {
                if (!origin.equals(store.origin())) store.reset(origin);
                call.resolve();
            } catch (IOException failure) {
                call.reject("Không lưu được địa chỉ.", "STORAGE");
            }
        });
    }

    @PluginMethod public void forget(PluginCall call) {
        SESSION.execute(() -> {
            try {
                if (store.origin().equals(call.getString("origin"))) store.reset(store.origin());
                call.resolve();
            } catch (IOException failure) {
                call.reject("Không thể dọn phiên.");
            }
        });
    }

    @PluginMethod public void request(PluginCall call) {
        SESSION.execute(() -> {
            String path = call.getString("path", "");
            String origin = store.origin();
            if (!origin.equals(call.getString("origin")) ||
                    !(LOGIN.equals(path) || REFRESH.equals(path) || LOGOUT.equals(path) || KEY.equals(path))) {
                call.reject("Thao tác không hợp lệ.");
                return;
            }
            try {
                HttpsURLConnection connection = Backend.open(origin, path);
                long timeout = KEY.equals(path) ? 8000 : 10000;
                try (var deadline = new Backend.Deadline(timeout, connection::disconnect)) {
                    call.resolve(exchange(connection, path, call, deadline));
                }
            } catch (Exception failure) {
                call.reject("Không thể kết nối an toàn tới máy chủ.");
            }
        });
    }

    private JSObject exchange(HttpsURLConnection connection, String path, PluginCall call,
            Backend.Deadline deadline) throws Exception {
        String secret = store.read();
        if (secret == null && !LOGIN.equals(path)) return new JSObject().put("status", 401);
        connection.setRequestProperty("X-CTU-Client", "android");
        if (secret != null) connection.setRequestProperty("X-CTU-Refresh", secret);
        if (KEY.equals(path) || LOGOUT.equals(path)) {
            String auth = call.getString("authorization", "");
            if (!auth.startsWith("Bearer apk.")) throw new IOException();
            connection.setRequestProperty("Authorization", auth);
        }
        if (!KEY.equals(path)) {
            connection.setRequestMethod("POST");
            byte[] bytes = LOGIN.equals(path) ? call.getString("body", "").getBytes(StandardCharsets.UTF_8) : new byte[0];
            connection.setDoOutput(true);
            connection.setFixedLengthStreamingMode(bytes.length);
            connection.setRequestProperty("Content-Type", "application/json");
            try (OutputStream output = connection.getOutputStream()) {
                output.write(bytes);
            }
        }
        int status = connection.getResponseCode();
        JSObject result = new JSObject().put("status", status);
        if (status == 401 && REFRESH.equals(path)) store.reset(store.origin());
        if (status == 204 && LOGOUT.equals(path)) return result;
        if (status >= 400 && status <= 599) {
            if (status == 429) result.put("wait", connection.getHeaderField("Retry-After"));
            String detail = status == 401 && LOGIN.equals(path) ? "Email hoặc mật khẩu không đúng."
                : status == 401 ? "Phiên đã hết hạn. Vui lòng đăng nhập lại."
                : "Không thể xác minh phiên. Vui lòng thử lại.";
            return result.put("data", new JSObject().put("detail", detail));
        }
        if (status != 200 || LOGOUT.equals(path)) throw new IOException();
        JSONObject response;
        try (InputStream stream = connection.getInputStream()) {
            ByteArrayOutputStream body = new ByteArrayOutputStream();
            byte[] buffer = new byte[1024];
            int size;
            while ((size = stream.read(buffer)) != -1) {
                deadline.check();
                if (body.size() + size > 8192) throw new IOException();
                body.write(buffer, 0, size);
            }
            response = new JSONObject(body.toString("UTF-8"));
        }
        deadline.check();
        // Never return raw headers, error payloads or a refresh credential to the bridge.
        if (KEY.equals(path)) {
            return result.put("data", new JSObject().put("key", response.getString("key"))
                .put("login_session_id", response.getString("login_session_id")));
        }
        String access = response.getString("access_token");
        String rotated = connection.getHeaderField("X-CTU-Refresh");
        if (rotated == null || !rotated.startsWith("apk.") || !access.startsWith("apk.")) throw new IOException();
        return deadline.accept(() -> {
            store.save(rotated);
            return result.put("data", new JSObject().put("access_token", access));
        });
    }
}
