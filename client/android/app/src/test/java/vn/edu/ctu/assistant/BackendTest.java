package vn.edu.ctu.assistant;

import static org.junit.Assert.*;
import org.junit.Test;

public class BackendTest {
    @Test public void slowResponseCannotKeepTheSessionQueueOrReturnLateData() throws Exception {
        java.util.concurrent.CountDownLatch disconnected = new java.util.concurrent.CountDownLatch(1);
        try (var deadline = new Backend.Deadline(100, disconnected::countDown)) {
            // A stream can keep sending data without ever hitting a per-read timeout.
            assertTrue("connection still open", disconnected.await(2, java.util.concurrent.TimeUnit.SECONDS));
            deadline.accept(() -> { fail("late response persisted"); return null; });
            fail("late response accepted");
        } catch (java.net.SocketTimeoutException expected) {
            assertEquals(0, disconnected.getCount());
        }
    }

    @Test public void slowLocalCommitMustNotTurnSuccessIntoTimeout() throws Exception {
        var disconnected = new java.util.concurrent.CountDownLatch(1);
        try (var deadline = new Backend.Deadline(100, disconnected::countDown)) {
            String result = deadline.accept(() -> {
                // The alarm may fire during persistence, after the response was accepted.
                assertTrue(disconnected.await(2, java.util.concurrent.TimeUnit.SECONDS));
                return "saved";
            });
            assertEquals("saved", result);
        }
    }

    @Test public void anOlderWebOnlyServerCannotReplaceTheSelectedBackend() {
        assertFalse(Backend.compatible(401, "application/problem+json", "test-id", null));
        assertFalse(Backend.compatible(302, "application/problem+json", "test-id", "https://ctu.localhost"));
        assertTrue(Backend.compatible(401, "application/problem+json", "test-id", "https://ctu.localhost"));
    }

    @Test public void onlyCanonicalHttpsOriginsCanReceiveCredentials() {
        assertTrue(Backend.accepts("https://localhost:11443"));
        assertTrue(Backend.accepts("https://assistant.example"));
        for (String invalid : new String[] { "http://localhost", "https://ctu.localhost",
                "https://user@host", "https://host?x", "https://host/api", "https://host#",
                "https://host:0", "https://host:65536", "https://host:", "https://127.1" }) {
            assertFalse(invalid, Backend.accepts(invalid));
        }
    }
}
