package org.leoraos.notas;

import android.app.Activity;
import android.graphics.Color;
import android.os.Build;
import android.os.Bundle;
import android.view.View;
import android.webkit.WebChromeClient;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;
import android.widget.Toast;

public class MainActivity extends Activity {
    private LocalAssetServer server;
    private WebView webView;
    private NotasBridge bridge;
    private long lastBackMs = 0L;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        if (Build.VERSION.SDK_INT >= 21) {
            getWindow().setStatusBarColor(Color.parseColor("#0C0F18"));
            getWindow().setNavigationBarColor(Color.parseColor("#0C0F18"));
        }

        FrameLayout root = new FrameLayout(this);
        root.setBackgroundColor(Color.parseColor("#0C0F18"));

        webView = new WebView(this);
        webView.setBackgroundColor(Color.parseColor("#0C0F18"));
        webView.setLayerType(View.LAYER_TYPE_HARDWARE, null);

        WebSettings s = webView.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setDatabaseEnabled(true);
        s.setUseWideViewPort(true);
        s.setLoadWithOverviewMode(false);
        s.setTextZoom(100);
        s.setCacheMode(WebSettings.LOAD_NO_CACHE);
        s.setBuiltInZoomControls(false);
        s.setDisplayZoomControls(false);

        bridge = new NotasBridge(this);
        webView.addJavascriptInterface(bridge, "LeoraNotas");
        webView.setWebViewClient(new WebViewClient());
        webView.setWebChromeClient(new WebChromeClient());

        root.addView(webView, new FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.MATCH_PARENT,
                FrameLayout.LayoutParams.MATCH_PARENT
        ));
        setContentView(root);

        try {
            server = new LocalAssetServer(this, "web", 18745);
            int port = server.start();
            webView.loadUrl("http://127.0.0.1:" + port + "/index.html");
        } catch (Exception e) {
            Toast.makeText(this, "Error iniciando LeoraNotas: " + e.getMessage(), Toast.LENGTH_LONG).show();
        }
    }

    @Override
    public void onBackPressed() {
        long now = System.currentTimeMillis();
        if (now - lastBackMs < 2000L) {
            super.onBackPressed();
        } else {
            lastBackMs = now;
            if (webView != null) {
                webView.evaluateJavascript("window.__onAndroidBack && window.__onAndroidBack()", null);
            }
            Toast.makeText(this, "Pulsa Atrás otra vez para salir", Toast.LENGTH_SHORT).show();
        }
    }

    @Override
    protected void onDestroy() {
        if (bridge != null) bridge.cleanup();
        if (webView != null) { webView.loadUrl("about:blank"); webView.destroy(); }
        if (server != null) server.stop();
        super.onDestroy();
    }
}
