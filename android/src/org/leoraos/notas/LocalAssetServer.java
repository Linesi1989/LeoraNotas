package org.leoraos.notas;

import android.content.Context;
import android.content.res.AssetManager;

import java.io.BufferedReader;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.net.InetAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;
import java.util.Locale;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class LocalAssetServer {
    private final AssetManager assets;
    private final String webRoot;
    private final int preferredPort;
    private ServerSocket serverSocket;
    private ExecutorService pool;
    private volatile boolean running = false;

    public LocalAssetServer(Context ctx, String webRoot, int preferredPort) {
        this.assets = ctx.getAssets();
        this.webRoot = webRoot;
        this.preferredPort = preferredPort;
    }

    public int start() throws IOException {
        InetAddress lo = InetAddress.getByName("127.0.0.1");
        try {
            serverSocket = new ServerSocket(preferredPort, 32, lo);
        } catch (IOException ignored) {
            serverSocket = new ServerSocket(0, 32, lo);
        }
        int port = serverSocket.getLocalPort();
        running = true;
        pool = Executors.newCachedThreadPool();
        pool.execute(() -> {
            while (running) {
                try {
                    final Socket s = serverSocket.accept();
                    pool.execute(() -> handle(s));
                } catch (IOException e) {
                    if (!running) break;
                }
            }
        });
        return port;
    }

    public void stop() {
        running = false;
        try { if (serverSocket != null) serverSocket.close(); } catch (IOException ignored) {}
        if (pool != null) pool.shutdownNow();
    }

    private void handle(Socket sock) {
        try {
            sock.setSoTimeout(8000);
            BufferedReader r = new BufferedReader(new InputStreamReader(sock.getInputStream(), StandardCharsets.US_ASCII));
            OutputStream out = sock.getOutputStream();
            String req = r.readLine();
            if (req == null || req.isEmpty()) return;
            String[] p = req.split(" ");
            if (p.length < 2) return;
            String path = p[1];
            int q = path.indexOf('?');
            if (q >= 0) path = path.substring(0, q);
            path = URLDecoder.decode(path, "UTF-8");
            if (path.isEmpty() || "/".equals(path)) path = "/index.html";
            if (path.contains("..")) {
                send(out, "403 Forbidden", "text/plain", "Forbidden".getBytes(StandardCharsets.UTF_8));
                return;
            }
            try (InputStream is = assets.open(webRoot + path)) {
                ByteArrayOutputStream b = new ByteArrayOutputStream();
                byte[] buf = new byte[16384];
                int n;
                while ((n = is.read(buf)) > 0) b.write(buf, 0, n);
                send(out, "200 OK", mime(path), b.toByteArray());
            } catch (IOException nf) {
                send(out, "404 Not Found", "text/plain", "Not Found".getBytes(StandardCharsets.UTF_8));
            }
        } catch (Exception ignored) {
        } finally {
            try { sock.close(); } catch (IOException ignored) {}
        }
    }

    private static void send(OutputStream out, String st, String mime, byte[] data) throws IOException {
        String h = "HTTP/1.1 " + st + "\r\nContent-Type: " + mime + "\r\nContent-Length: " + data.length
                + "\r\nCache-Control: no-store\r\nConnection: close\r\n\r\n";
        out.write(h.getBytes(StandardCharsets.US_ASCII));
        out.write(data);
        out.flush();
    }

    private static String mime(String p) {
        String s = p.toLowerCase(Locale.US);
        if (s.endsWith(".html")) return "text/html; charset=utf-8";
        if (s.endsWith(".js")) return "application/javascript; charset=utf-8";
        if (s.endsWith(".css")) return "text/css; charset=utf-8";
        if (s.endsWith(".svg")) return "image/svg+xml";
        if (s.endsWith(".png")) return "image/png";
        return "application/octet-stream";
    }
}
