package vn.edu.ctu.assistant;

import android.content.Context;
import android.content.SharedPreferences;
import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyProperties;
import android.util.Base64;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.KeyStore;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

final class SessionStore {
    private static final String ALIAS = "ctu.refresh.v1";
    private final SharedPreferences state;

    SessionStore(Context context) {
        state = context.getSharedPreferences("ctu-server", Context.MODE_PRIVATE);
    }

    String origin() {
        return state.getString("origin", "");
    }

    private static SecretKey key(boolean create) throws GeneralSecurityException, IOException {
        KeyStore keys = KeyStore.getInstance("AndroidKeyStore");
        keys.load(null);
        SecretKey existing = (SecretKey) keys.getKey(ALIAS, null);
        if (existing != null) return existing;
        if (!create) throw new GeneralSecurityException();
        KeyGenerator generator = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore");
        generator.init(new KeyGenParameterSpec.Builder(ALIAS,
                KeyProperties.PURPOSE_ENCRYPT | KeyProperties.PURPOSE_DECRYPT)
            .setKeySize(256).setBlockModes(KeyProperties.BLOCK_MODE_GCM)
            .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE).build());
        return generator.generateKey();
    }

    // Change the origin and forget the old ciphertext in one durable transaction.
    void reset(String origin) throws IOException {
        String previous = origin();
        if (!state.edit().clear().putString("origin", origin).commit()) {
            // A failed commit still published the new map in RAM. Roll back the
            // destination even if the disk stays full. Never resurrect a secret.
            state.edit().clear().putString("origin", previous).commit();
            throw new IOException();
        }
    }

    void save(String refresh) throws GeneralSecurityException, IOException {
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, key(true));
        cipher.updateAAD(origin().getBytes(StandardCharsets.UTF_8));
        byte[] sealed = cipher.doFinal(refresh.getBytes(StandardCharsets.UTF_8));
        if (!state.edit().putString("iv", Base64.encodeToString(cipher.getIV(), Base64.NO_WRAP))
                .putString("sealed", Base64.encodeToString(sealed, Base64.NO_WRAP)).commit()) {
            reset(origin());
            throw new IOException();
        }
    }

    String read() throws IOException {
        String sealed = state.getString("sealed", null);
        if (sealed == null) return null;
        try {
            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            byte[] iv = Base64.decode(state.getString("iv", ""), Base64.NO_WRAP);
            cipher.init(Cipher.DECRYPT_MODE, key(false), new GCMParameterSpec(128, iv));
            cipher.updateAAD(origin().getBytes(StandardCharsets.UTF_8));
            return new String(cipher.doFinal(Base64.decode(sealed, Base64.NO_WRAP)), StandardCharsets.UTF_8);
        } catch (GeneralSecurityException | IllegalArgumentException failure) {
            reset(origin());
            return null;
        }
    }
}
