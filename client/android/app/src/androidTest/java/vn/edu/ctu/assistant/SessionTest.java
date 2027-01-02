package vn.edu.ctu.assistant;

import static org.junit.Assert.*;

import android.content.Context;
import android.content.ContextWrapper;
import android.content.SharedPreferences;
import android.os.SystemClock;
import android.webkit.WebView;
import androidx.test.core.app.ActivityScenario;
import androidx.test.ext.junit.runners.AndroidJUnit4;
import androidx.test.platform.app.InstrumentationRegistry;
import java.io.File;
import java.nio.file.Files;
import java.util.UUID;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.TimeUnit;
import org.json.JSONObject;
import org.junit.Test;
import org.junit.runner.RunWith;

@RunWith(AndroidJUnit4.class)
public class SessionTest {
    @Test public void encryptedSecretSurvivesReopenButNotServerChange() throws Exception {
        Context context = new ContextWrapper(InstrumentationRegistry.getInstrumentation().getTargetContext()) {
            @Override public SharedPreferences getSharedPreferences(String name, int mode) {
                return super.getSharedPreferences("test-" + name, mode);
            }
        };
        SessionStore store = new SessionStore(context);
        store.reset("https://a.example");
        String marker = UUID.randomUUID().toString();
        store.save(marker);
        assertTrue(marker.equals(new SessionStore(context).read()));
        assertFalse(context.getSharedPreferences("ctu-server", 0).getAll().toString().contains(marker));
        store.reset("https://b.example");
        assertNull(new SessionStore(context).read());
    }

    @Test public void failedWriteCannotSilentlySwitchServers() throws Exception {
        Context app = InstrumentationRegistry.getInstrumentation().getTargetContext();
        SharedPreferences prefs = app.getSharedPreferences("test-disk", 0);
        assertTrue(prefs.edit().clear().putString("origin", "https://a.example").commit());
        Context broken = new ContextWrapper(app) {
            @Override public SharedPreferences getSharedPreferences(String name, int mode) {
                return (SharedPreferences) java.lang.reflect.Proxy.newProxyInstance(
                    getClassLoader(), new Class<?>[]{SharedPreferences.class}, (p, method, args) -> {
                        if (!method.getName().equals("edit")) return method.invoke(prefs, args);
                        SharedPreferences.Editor editor = prefs.edit();
                        return java.lang.reflect.Proxy.newProxyInstance(
                            getClassLoader(), new Class<?>[]{SharedPreferences.Editor.class}, (proxy, op, values) -> {
                                Object result = op.invoke(editor, values);
                                // commit publishes in memory even when disk I/O fails.
                                if (op.getName().equals("commit")) return false;
                                return result == editor ? proxy : result;
                            });
                    });
            }
        };
        try {
            new SessionStore(broken).reset("https://b.example");
            fail("storage error required");
        } catch (java.io.IOException expected) {
            assertEquals("https://a.example", new SessionStore(broken).origin());
        }
    }

    private ActivityScenario<MainActivity> screen;

    private boolean evaluate(String script) throws Exception {
        ArrayBlockingQueue<String> result = new ArrayBlockingQueue<>(1);
        screen.onActivity(activity -> {
            WebView view = activity.getBridge().getWebView();
            view.evaluateJavascript("(() => { const q = s => document.querySelector(s); " + script + " })()", result::offer);
        });
        return "true".equals(result.poll(5, TimeUnit.SECONDS));
    }

    private void waitFor(String label, String condition) throws Exception {
        long end = SystemClock.elapsedRealtime() + 20000;
        while (SystemClock.elapsedRealtime() < end) {
            if (evaluate("return !!(" + condition + ")")) return;
            SystemClock.sleep(150);
        }
        fail(label);
    }

    private void fill(String selector, String value) throws Exception {
        assertTrue(evaluate("const e=q('" + selector + "');" +
            "Object.getOwnPropertyDescriptor(Object.getPrototypeOf(e),'value').set.call(e," +
            JSONObject.quote(value) + ");e.dispatchEvent(new Event('input',{bubbles:true}));return true"));
    }

    // Provision a one-use account in the disposable stack. No credentials in the APK or runner args.
    @Test public void personalChatThroughRealBackend() throws Exception {
        Context app = InstrumentationRegistry.getInstrumentation().getTargetContext();
        assertEquals("vn.edu.ctu.assistant", app.getPackageName());
        File input = new File(app.getFilesDir(), "check30");
        JSONObject config = new JSONObject(new String(Files.readAllBytes(input.toPath()), "UTF-8"));
        assertTrue(input.delete());
        try (ActivityScenario<MainActivity> activity = ActivityScenario.launch(MainActivity.class)) {
            screen = activity;
            waitFor("bootstrap", "q('#mobile-backend-url') || q('#email') || q('.shell')");
            String origin = JSONObject.quote(config.getString("origin"));
            if (evaluate("return !!q('button.server-choice') && !q('.server-choice').textContent.endsWith(" + origin + ")")) {
                evaluate("q('button.server-choice').click()");
            }
            if (evaluate("return !!q('#mobile-backend-url')")) {
                fill("#mobile-backend-url", "http://localhost");
                evaluate("q('form .primary').click()");
                waitFor("no cleartext", "q('[role=alert]')?.textContent.includes('HTTPS')");
                fill("#mobile-backend-url", "https://localhost:1");
                evaluate("q('form .primary').click()");
                waitFor("no fallback", "q('[role=alert]')?.textContent.includes('Máy chủ chưa đổi')");
                fill("#mobile-backend-url", config.getString("origin"));
                evaluate("q('form .primary').click()");
            }
            waitFor("login", "q('#email')");
            assertTrue(evaluate("return q('.server-choice').innerText === 'Đổi máy chủ · ' + (" + JSONObject.quote(config.getString("origin")) + ")"));
            assertTrue(evaluate("return !q('#email').value && !q('#password').value && !history.state"));
            assertNull(new SessionStore(app).read());
            fill("#email", config.getString("email"));
            fill("#password", config.getString("password"));
            evaluate("q('form .primary').click()");
            waitFor("consent", "q('.privacy')");
            evaluate("q('.panel .primary').click()");
            waitFor("chat", "q('.shell-mobile textarea')");
            assertTrue(evaluate("return !q('[href*=admin],[href*=legal]')"));
            // Back dismisses the IME first on devices with a software keyboard.
            androidx.test.espresso.Espresso.closeSoftKeyboard();
            evaluate("q('.shell-menu').click()");
            waitFor("drawer", "q('dialog[open]')");
            InstrumentationRegistry.getInstrumentation().sendKeyDownUpSync(android.view.KeyEvent.KEYCODE_BACK);
            waitFor("back", "!q('dialog[open]') && q('textarea')");
            // Cut one WebView stream after the first chunk, keep real HTTP and the same run.
            if (config.optBoolean("interrupt")) {
                evaluate("const original=window.fetch; window.fetch=async (req,opts)=>{" +
                    "const res=await original(req,opts);if(!res.url.endsWith('/events'))return res;" +
                    "if(window.cut){window.resumed=Number(opts.headers.get('last-event-id'))>0;return res;}" +
                    "window.cut=true;const reader=res.body.getReader();const chunk=await reader.read();" +
                    "reader.cancel();return new Response(chunk.value,{headers:res.headers});}");
            }
            fill("textarea", "Chào bạn");
            assertTrue(evaluate("const box=q('textarea');box.dispatchEvent(new KeyboardEvent('keydown'," +
                "{key:'Enter',isComposing:true,bubbles:true}));return box.value==='Chào bạn'"));
            waitFor("enabled", "q('.send:not(:disabled)')");
            evaluate("q('.send').click()");
            waitFor("SSE", "q('.pending')?.textContent.includes('Đang ')");
            waitFor("answer", "q('article.assistant .answer-actions')");
            assertTrue(evaluate("return q('article.assistant .answer-actions button')?.innerText.includes('Báo sai')"));
            assertTrue(evaluate("return q('article.assistant').innerText.includes('Đại học Cần Thơ') && document.querySelectorAll('article.user').length===1"));
            assertTrue(evaluate("return !/apk\\./.test(JSON.stringify([localStorage,sessionStorage,history.state]))"));
            if (config.optBoolean("interrupt")) assertTrue(evaluate("return window.resumed"));
            if (config.optBoolean("leave")) return;
            fill("textarea", "Chào trợ lý");
            waitFor("send again", "q('.send:not(:disabled)')");
            evaluate("q('.send').click()");
            waitFor("cancel enabled", "q('.send[aria-label=Dừng]:not(:disabled)')");
            evaluate("q('.send').click()");
            waitFor("cancel", "document.body.innerText.includes('Đã dừng lượt hỏi')");
            activity.recreate();
            waitFor("restore", "q('.shell-mobile textarea')");
            evaluate("q('.shell-account').click()");
            waitFor("profile", "q('dialog[open] .intro')");
            assertTrue(evaluate("return q('dialog[open] .intro').innerText.includes(" + JSONObject.quote(config.getString("email")) + ")"));
            // Simulate a native storage failure AFTER a successful server-side password change.
            boolean fault = config.optBoolean("fault");
            if (fault) evaluate("const promise=Capacitor.nativePromise; Capacitor.nativePromise=(p,m,o) => " +
                "m==='forget' ? Promise.reject(new Error('storage unavailable')) : promise(p,m,o)");
            String replacement = UUID.randomUUID().toString();
            evaluate("[...document.querySelectorAll('dialog[open] button')].find(b=>b.innerText.trim()==='Đổi mật khẩu').click()");
            waitFor("change password", "q('#current')");
            fill("#current", config.getString("password"));
            fill("#replacement", replacement);
            fill("#confirmation", replacement);
            evaluate("q('dialog[open] .primary').click()");
            waitFor("must exit after password change even if cleanup fails", "q('#email') && !q('.shell')");
            if (fault) waitFor("cleanup warning", "q('[role=alert]')?.innerText.includes('Đã đổi mật khẩu')");
            fill("#email", config.getString("email"));
            fill("#password", replacement);
            evaluate("q('form .primary').click()");
            waitFor("returning user", "q('.shell-mobile textarea')");
            evaluate("q('.shell-account').click()");
            waitFor("account", "q('dialog[open] .intro')");
            evaluate("[...document.querySelectorAll('dialog[open] button')].find(b=>b.innerText.trim()==='Đăng xuất').click()");
            waitFor("logout", "q('#email') && !q('.shell')");
            if (fault) waitFor("warning", "q('[role=alert]')?.innerText.includes('Đã đăng xuất')");
            else assertNull(new SessionStore(app).read());
            activity.recreate();
            waitFor("revoked", "q('#email') && !q('.shell')");
        }
    }
}
