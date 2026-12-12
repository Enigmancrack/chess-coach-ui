package com.enigmancrack.chesscoach;

import android.content.Context;

import com.chaquo.python.Python;
import com.chaquo.python.android.AndroidPlatform;

import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.Socket;

import android.app.Activity;
import android.os.Bundle;
import android.view.ViewGroup;
import android.webkit.WebChromeClient;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;

/**
 * Single-activity host: start the Python HTTP server on loopback, then point a
 * WebView at it. Everything (board, coach, Stockfish) stays on the device.
 */
public class MainActivity extends Activity {
    private static final int PORT = 8770;
    private WebView web;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        getWindow().addFlags(android.view.WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);

        web = new WebView(this);
        WebSettings settings = web.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setMediaPlaybackRequiresUserGesture(false);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(false);
        settings.setCacheMode(WebSettings.LOAD_DEFAULT);
        web.setWebViewClient(new WebViewClient());
        web.setWebChromeClient(new WebChromeClient());
        web.setBackgroundColor(0xFF1F1D1B);

        FrameLayout root = new FrameLayout(this);
        root.addView(web, new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.MATCH_PARENT));
        setContentView(root);

        startServer();
        waitForServerAndLoad();
    }

    private void startServer() {
        Thread thread = new Thread(() -> {
            try {
                if (!Python.isStarted()) {
                    Python.start(new AndroidPlatform(getApplicationContext()));
                }
                Python.getInstance().getModule("android_entry").callAttr(
                        "start",
                        getFilesDir().getAbsolutePath(),
                        getApplicationInfo().nativeLibraryDir);
            } catch (Throwable error) {
                showFatal(error);
            }
        }, "coach-server");
        thread.setDaemon(true);
        thread.start();
    }

    private void waitForServerAndLoad() {
        Thread thread = new Thread(() -> {
            for (int attempt = 0; attempt < 120; attempt++) {
                try (Socket socket = new Socket()) {
                    socket.connect(new InetSocketAddress("127.0.0.1", PORT), 300);
                    runOnUiThread(() -> web.loadUrl("http://127.0.0.1:" + PORT + "/"));
                    return;
                } catch (IOException ignored) {
                    try {
                        Thread.sleep(500);
                    } catch (InterruptedException stop) {
                        return;
                    }
                }
            }
            showFatal(new IllegalStateException("the local server did not start"));
        }, "coach-wait");
        thread.setDaemon(true);
        thread.start();
    }

    private void showFatal(Throwable error) {
        String message = error.getClass().getSimpleName() + ": " + error.getMessage();
        String html = "<html><body style='background:#1f1d1b;color:#e8e2d8;"
                + "font-family:sans-serif;padding:24px'>"
                + "<h2>Chess Coach could not start</h2><pre>"
                + android.text.TextUtils.htmlEncode(message)
                + "</pre></body></html>";
        runOnUiThread(() -> web.loadDataWithBaseURL(null, html, "text/html", "utf-8", null));
    }

    @Override
    public void onBackPressed() {
        if (web != null && web.canGoBack()) {
            web.goBack();
        } else {
            super.onBackPressed();
        }
    }
}
