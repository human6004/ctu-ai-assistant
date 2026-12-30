package vn.edu.ctu.assistant;

import java.io.IOException;
import java.net.URI;
import java.net.SocketTimeoutException;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;
import javax.net.ssl.HttpsURLConnection;

final class Backend {
    static final String APP_ORIGIN = "https://ctu.localhost";

    static boolean compatible(int status, String type, String requestId, String allowedOrigin) {
        return status == 401 && "application/problem+json".equals(type) && requestId != null
            && APP_ORIGIN.equals(allowedOrigin);
    }

    static boolean accepts(String origin) {
        try {
            URI uri = URI.create(origin);
            String host = uri.getHost();
            int port = uri.getPort();
            return host != null && !"ctu.localhost".equalsIgnoreCase(host)
                && port != 0 && port <= 65535
                && origin.equals("https://" + host + (port == -1 ? "" : ":" + port));
        } catch (IllegalArgumentException malformed) {
            return false;
        }
    }

    private static final ScheduledExecutorService TIMER = Executors.newSingleThreadScheduledExecutor();

    // Bound the network phase only. Once a response is accepted, a slow
    // Keystore write must not convert a successful login into a reported failure.
    static final class Deadline implements AutoCloseable {
        private final long end;
        private final Runnable disconnect;
        private final ScheduledFuture<?> alarm;

        Deadline(long millis, Runnable disconnect) {
            this.end = System.nanoTime() + TimeUnit.MILLISECONDS.toNanos(millis);
            this.disconnect = disconnect;
            this.alarm = TIMER.schedule(disconnect, millis, TimeUnit.MILLISECONDS);
        }

        void check() throws SocketTimeoutException {
            if (System.nanoTime() - end >= 0) throw new SocketTimeoutException();
        }

        <T> T accept(java.util.concurrent.Callable<T> commit) throws Exception {
            check();
            return commit.call();
        }

        @Override public void close() {
            if (alarm.cancel(false)) disconnect.run();
        }
    }

    static HttpsURLConnection open(String origin, String path) throws IOException {
        if (!accepts(origin)) throw new IOException();
        HttpsURLConnection connection = (HttpsURLConnection) URI.create(origin + path).toURL().openConnection();
        connection.setInstanceFollowRedirects(false);
        connection.setUseCaches(false);
        connection.setConnectTimeout(8000);
        connection.setReadTimeout(8000);
        return connection;
    }
}
