package org.leoraos.notas;

import android.Manifest;
import android.app.Activity;
import android.app.AlarmManager;
import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.media.MediaPlayer;
import android.media.MediaRecorder;
import android.os.Build;
import android.webkit.JavascriptInterface;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.nio.charset.StandardCharsets;

/**
 * Native Android bridge for LeoraNotas: real M4A voice recording, playback, AlarmManager reminders,
 * persistent disk storage, and native Share sheet.
 */
public class NotasBridge {
    private final Activity activity;
    private final File dataFile;
    private final File voiceDir;
    private MediaRecorder recorder;
    private MediaPlayer player;
    private String recordingId = "";
    private String playingId = "";

    public NotasBridge(Activity activity) {
        this.activity = activity;
        this.dataFile = new File(activity.getFilesDir(), "leora_notas_v1.json");
        this.voiceDir = new File(activity.getFilesDir(), "voicenotes");
        if (!voiceDir.exists()) voiceDir.mkdirs();
    }

    @JavascriptInterface
    public synchronized String loadData() {
        if (!dataFile.isFile()) return "{}";
        try (FileInputStream fis = new FileInputStream(dataFile)) {
            ByteArrayOutputStream baos = new ByteArrayOutputStream();
            byte[] buf = new byte[8192];
            int n;
            while ((n = fis.read(buf)) > 0) baos.write(buf, 0, n);
            return baos.toString("UTF-8");
        } catch (Exception e) {
            return "{}";
        }
    }

    @JavascriptInterface
    public synchronized boolean saveData(String json) {
        if (json == null) return false;
        File tmp = new File(activity.getFilesDir(), "leora_notas_v1.tmp");
        try (FileOutputStream fos = new FileOutputStream(tmp)) {
            fos.write(json.getBytes(StandardCharsets.UTF_8));
            fos.flush();
            return tmp.renameTo(dataFile);
        } catch (Exception e) {
            return false;
        }
    }

    @JavascriptInterface
    public boolean hasAudioPermission() {
        if (Build.VERSION.SDK_INT < 23) return true;
        return activity.checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED;
    }

    @JavascriptInterface
    public void requestAudioPermission() {
        if (Build.VERSION.SDK_INT >= 23) {
            activity.runOnUiThread(() ->
                    activity.requestPermissions(new String[]{Manifest.permission.RECORD_AUDIO}, 101));
        }
    }

    @JavascriptInterface
    public synchronized String startRecording(String id) {
        if (!hasAudioPermission()) {
            requestAudioPermission();
            return "ERR_PERM";
        }
        stopRecording();
        stopPlayback();
        try {
            File out = new File(voiceDir, safeId(id) + ".m4a");
            MediaRecorder r = new MediaRecorder();
            r.setAudioSource(MediaRecorder.AudioSource.MIC);
            r.setOutputFormat(MediaRecorder.OutputFormat.MPEG_4);
            r.setAudioEncoder(MediaRecorder.AudioEncoder.AAC);
            r.setAudioEncodingBitRate(96000);
            r.setAudioSamplingRate(44100);
            r.setOutputFile(out.getAbsolutePath());
            r.prepare();
            r.start();
            recorder = r;
            recordingId = safeId(id);
            return "OK:" + out.getName();
        } catch (Exception e) {
            releaseRecorder();
            return "ERR:" + e.getMessage();
        }
    }

    @JavascriptInterface
    public synchronized String stopRecording() {
        if (recorder == null) return "IDLE";
        String id = recordingId;
        try {
            recorder.stop();
        } catch (Exception ignored) {
        }
        releaseRecorder();
        File f = new File(voiceDir, id + ".m4a");
        long kb = f.isFile() ? Math.max(1, f.length() / 1024) : 0;
        return "OK:" + kb;
    }

    private void releaseRecorder() {
        if (recorder != null) {
            try { recorder.release(); } catch (Exception ignored) {}
            recorder = null;
        }
        recordingId = "";
    }

    @JavascriptInterface
    public synchronized String playVoice(String id) {
        stopRecording();
        String sid = safeId(id);
        if (player != null && sid.equals(playingId)) {
            if (player.isPlaying()) {
                player.pause();
                return "PAUSED";
            } else {
                player.start();
                return "PLAYING";
            }
        }
        stopPlayback();
        File f = new File(voiceDir, sid + ".m4a");
        if (!f.isFile()) return "ERR_MISSING";
        try {
            MediaPlayer mp = new MediaPlayer();
            mp.setDataSource(f.getAbsolutePath());
            mp.setOnCompletionListener(m -> {
                playingId = "";
                stopPlayback();
            });
            mp.prepare();
            mp.start();
            player = mp;
            playingId = sid;
            return "PLAYING";
        } catch (Exception e) {
            stopPlayback();
            return "ERR:" + e.getMessage();
        }
    }

    @JavascriptInterface
    public synchronized void stopPlayback() {
        if (player != null) {
            try { if (player.isPlaying()) player.stop(); } catch (Exception ignored) {}
            try { player.release(); } catch (Exception ignored) {}
            player = null;
        }
        playingId = "";
    }

    @JavascriptInterface
    public synchronized boolean deleteVoiceFile(String id) {
        if (safeId(id).equals(playingId)) stopPlayback();
        File f = new File(voiceDir, safeId(id) + ".m4a");
        return !f.exists() || f.delete();
    }

    @JavascriptInterface
    public boolean scheduleReminder(int reqCode, long triggerAtMs, String title, String body) {
        try {
            if (Build.VERSION.SDK_INT >= 33 &&
                    activity.checkSelfPermission("android.permission.POST_NOTIFICATIONS") != PackageManager.PERMISSION_GRANTED) {
                activity.runOnUiThread(() ->
                        activity.requestPermissions(new String[]{"android.permission.POST_NOTIFICATIONS"}, 102));
            }
            AlarmManager am = (AlarmManager) activity.getSystemService(Context.ALARM_SERVICE);
            if (am == null) return false;
            Intent i = new Intent(activity, ReminderReceiver.class);
            i.putExtra("title", title);
            i.putExtra("body", body);
            i.putExtra("nid", reqCode);
            int flags = PendingIntent.FLAG_UPDATE_CURRENT | (Build.VERSION.SDK_INT >= 23 ? PendingIntent.FLAG_IMMUTABLE : 0);
            PendingIntent pi = PendingIntent.getBroadcast(activity, reqCode, i, flags);
            am.set(AlarmManager.RTC_WAKEUP, triggerAtMs, pi);
            return true;
        } catch (Exception e) {
            return false;
        }
    }

    @JavascriptInterface
    public void cancelReminder(int reqCode) {
        try {
            AlarmManager am = (AlarmManager) activity.getSystemService(Context.ALARM_SERVICE);
            if (am == null) return;
            Intent i = new Intent(activity, ReminderReceiver.class);
            int flags = PendingIntent.FLAG_UPDATE_CURRENT | (Build.VERSION.SDK_INT >= 23 ? PendingIntent.FLAG_IMMUTABLE : 0);
            PendingIntent pi = PendingIntent.getBroadcast(activity, reqCode, i, flags);
            am.cancel(pi);
        } catch (Exception ignored) {}
    }

    @JavascriptInterface
    public void shareText(String title, String body) {
        activity.runOnUiThread(() -> {
            Intent send = new Intent(Intent.ACTION_SEND);
            send.setType("text/plain");
            send.putExtra(Intent.EXTRA_SUBJECT, title);
            send.putExtra(Intent.EXTRA_TEXT, (title != null && !title.isEmpty() ? title + "\n\n" : "") + (body != null ? body : ""));
            activity.startActivity(Intent.createChooser(send, "Compartir nota"));
        });
    }

    public void cleanup() {
        stopRecording();
        stopPlayback();
    }

    private static String safeId(String s) {
        if (s == null || s.isEmpty()) return "memo";
        return s.replaceAll("[^A-Za-z0-9_-]", "");
    }
}
