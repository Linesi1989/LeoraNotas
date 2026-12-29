(function () {
  const FOLDERS = ["Todas", "Notas rápidas", "Trabajo", "Personal", "Ideas"];
  const LS_KEY = "leora_notas_backup_v1";
  const bridge = window.LeoraNotas || null;

  let store = { notes: [], voices: [], reminders: [] };
  let activeTab = "notes";
  let activeFolder = "Todas";
  let editingId = null;
  let recording = false;
  let recId = "";
  let recStart = 0;
  let recTimer = null;
  let playingVoiceId = "";

  const $ = (id) => document.getElementById(id);

  function toast(msg) {
    const el = $("toast");
    el.textContent = msg;
    el.classList.remove("hidden");
    clearTimeout(toast._t);
    toast._t = setTimeout(() => el.classList.add("hidden"), 2100);
  }

  function loadStore() {
    let raw = "{}";
    try { raw = bridge ? bridge.loadData() : (localStorage.getItem(LS_KEY) || "{}"); } catch (_) {}
    try {
      const parsed = JSON.parse(raw || "{}");
      store.notes = Array.isArray(parsed.notes) ? parsed.notes : [];
      store.voices = Array.isArray(parsed.voices) ? parsed.voices : [];
      store.reminders = Array.isArray(parsed.reminders) ? parsed.reminders : [];
    } catch (_) {}
    if (!store.notes.length && !store.voices.length && !store.reminders.length) {
      store.notes.push({
        id: uid(),
        folder: "Notas rápidas",
        title: "Bienvenido a LeoraNotas",
        body: "Escribe notas rápidas, graba notas de voz en M4A y programa recordatorios con notificación.\n\n- [ ] Probar una nota de voz\n- [ ] Crear tu primer recordatorio",
        pinned: true,
        updatedAt: nowIso(),
      });
      saveStore();
    }
  }

  function saveStore() {
    const json = JSON.stringify(store);
    try { localStorage.setItem(LS_KEY, json); } catch (_) {}
    try { if (bridge) bridge.saveData(json); } catch (_) {}
  }

  function uid() { return "n" + Date.now().toString(36) + Math.random().toString(36).slice(2, 7); }
  function nowIso() { return new Date().toISOString().slice(0, 16).replace("T", " "); }
  function fmtSec(s) {
    const m = Math.floor(s / 60), ss = s % 60;
    return String(m).padStart(2, "0") + ":" + String(ss).padStart(2, "0");
  }

  function switchTab(tab) {
    activeTab = tab;
    document.querySelectorAll(".view").forEach((v) => v.classList.remove("active"));
    $("view-" + tab).classList.add("active");
    document.querySelectorAll(".tab").forEach((b) => b.classList.toggle("on", b.dataset.tab === tab));
    $("btn-primary-add").style.display = tab === "notes" ? "" : "none";
    renderAll();
  }

  function renderFolders() {
    const strip = $("folder-strip");
    strip.innerHTML = "";
    FOLDERS.forEach((f) => {
      const cnt = f === "Todas" ? store.notes.length : store.notes.filter((n) => n.folder === f).length;
      const b = document.createElement("button");
      b.type = "button";
      b.className = "fchip" + (activeFolder === f ? " on" : "");
      b.textContent = `${f} (${cnt})`;
      b.onclick = () => { activeFolder = f; renderNotes(); renderFolders(); };
      strip.appendChild(b);
    });
  }

  function renderNotes() {
    const q = ($("note-search").value || "").trim().toLowerCase();
    const list = $("notes-list");
    const items = store.notes
      .filter((n) => (activeFolder === "Todas" || n.folder === activeFolder))
      .filter((n) => !q || n.title.toLowerCase().includes(q) || n.body.toLowerCase().includes(q))
      .sort((a, b) => (b.pinned ? 1 : 0) - (a.pinned ? 1 : 0) || (b.updatedAt || "").localeCompare(a.updatedAt || ""));
    list.innerHTML = "";
    if (!items.length) {
      list.innerHTML = '<div class="empty">No hay notas aquí. Toca «+ Nueva» para crear una.</div>';
      return;
    }
    items.forEach((n) => {
      const el = document.createElement("div");
      el.className = "note-card" + (n.pinned ? " pinned" : "");
      el.innerHTML = `
        <div class="nc-top">
          <div class="nc-title">${n.pinned ? "📌 " : ""}${esc(n.title || "Sin título")}</div>
          <span class="nc-folder">${esc(n.folder || "Notas rápidas")}</span>
        </div>
        <div class="nc-preview">${esc(n.body || "Nota vacía")}</div>
        <div class="nc-date">${esc(n.updatedAt || "")}</div>`;
      el.onclick = () => openEditor(n.id);
      list.appendChild(el);
    });
  }

  function openEditor(id) {
    let note = store.notes.find((n) => n.id === id);
    if (!note) {
      note = {
        id: uid(),
        folder: activeFolder === "Todas" ? "Notas rápidas" : activeFolder,
        title: "",
        body: "",
        pinned: false,
        updatedAt: nowIso(),
      };
      store.notes.unshift(note);
      saveStore();
    }
    editingId = note.id;
    const sel = $("ed-folder");
    sel.innerHTML = FOLDERS.filter((f) => f !== "Todas").map((f) => `<option value="${esc(f)}">${esc(f)}</option>`).join("");
    sel.value = note.folder || "Notas rápidas";
    $("ed-title").value = note.title || "";
    $("ed-body").value = note.body || "";
    $("ed-date").textContent = note.updatedAt || "";
    $("ed-pin").classList.toggle("on", Boolean(note.pinned));
    $("editor-sheet").classList.remove("hidden");
  }

  function persistEditing() {
    if (!editingId) return;
    const note = store.notes.find((n) => n.id === editingId);
    if (!note) return;
    note.title = ($("ed-title").value || "").trim() || "Sin título";
    note.body = $("ed-body").value || "";
    note.folder = $("ed-folder").value || "Notas rápidas";
    note.updatedAt = nowIso();
    saveStore();
  }

  function closeEditor() {
    persistEditing();
    editingId = null;
    $("editor-sheet").classList.add("hidden");
    renderFolders();
    renderNotes();
  }

  function toggleRecord() {
    if (!recording) {
      recId = "v" + Date.now();
      const res = bridge ? bridge.startRecording(recId) : "ERR_NO_BRIDGE";
      if (res === "ERR_PERM") {
        toast("Concede permiso de micrófono y vuelve a tocar Grabar");
        return;
      }
      if (!String(res).startsWith("OK:")) {
        toast("No se pudo iniciar grabación: " + res);
        return;
      }
      recording = true;
      recStart = Date.now();
      $("btn-rec").textContent = "⏹ Detener";
      $("btn-rec").classList.add("recording");
      $("rec-hint").textContent = "Grabando audio… habla cerca del micrófono";
      recTimer = setInterval(() => {
        $("rec-timer").textContent = fmtSec(Math.floor((Date.now() - recStart) / 1000));
      }, 250);
    } else {
      clearInterval(recTimer);
      const sec = Math.max(1, Math.floor((Date.now() - recStart) / 1000));
      const res = bridge ? bridge.stopRecording() : "OK:0";
      recording = false;
      $("btn-rec").textContent = "🎙️ Grabar";
      $("btn-rec").classList.remove("recording");
      $("rec-timer").textContent = "00:00";
      $("rec-hint").textContent = "Toca para grabar una nota de voz en alta calidad (M4A)";
      const kb = String(res).startsWith("OK:") ? res.slice(3) : "1";
      store.voices.unshift({
        id: recId,
        name: "Nota de voz · " + nowIso(),
        durationSec: sec,
        sizeKb: kb,
        createdAt: nowIso(),
      });
      saveStore();
      renderVoices();
      toast("Nota de voz guardada (" + fmtSec(sec) + ")");
    }
  }

  function renderVoices() {
    const list = $("voice-list");
    list.innerHTML = "";
    if (!store.voices.length) {
      list.innerHTML = '<div class="empty">Aún no tienes notas de voz grabadas.</div>';
      return;
    }
    store.voices.forEach((v) => {
      const el = document.createElement("div");
      el.className = "voice-card";
      const isPlaying = playingVoiceId === v.id;
      el.innerHTML = `
        <button class="vc-play" type="button">${isPlaying ? "❚❚" : "▶"}</button>
        <div class="vc-info">
          <div class="vc-name">${esc(v.name)}</div>
          <div class="vc-meta">${fmtSec(v.durationSec || 1)} · ${esc(String(v.sizeKb || "?"))} KB · M4A</div>
        </div>
        <button class="ghost-btn danger" type="button">🗑</button>`;
      el.querySelector(".vc-play").onclick = () => {
        if (!bridge) { toast("Reproducción disponible en el teléfono Android"); return; }
        const st = bridge.playVoice(v.id);
        playingVoiceId = st === "PLAYING" ? v.id : "";
        renderVoices();
      };
      el.querySelector(".danger").onclick = () => {
        if (bridge) bridge.deleteVoiceFile(v.id);
        store.voices = store.voices.filter((x) => x.id !== v.id);
        if (playingVoiceId === v.id) playingVoiceId = "";
        saveStore();
        renderVoices();
        toast("Nota de voz eliminada");
      };
      list.appendChild(el);
    });
  }

  function addReminder() {
    const title = ($("rem-title").value || "").trim();
    const whenVal = $("rem-when").value;
    if (!title) { toast("Escribe el texto del recordatorio"); return; }
    const triggerMs = whenVal ? new Date(whenVal).getTime() : (Date.now() + 15 * 60000);
    const reqCode = Math.floor(Math.random() * 800000) + 1000;
    const item = {
      id: uid(),
      reqCode,
      title,
      whenMs: triggerMs,
      whenLabel: new Date(triggerMs).toLocaleString("es-ES", { dateStyle: "short", timeStyle: "short" }),
      done: false,
    };
    store.reminders.unshift(item);
    saveStore();
    if (bridge && triggerMs > Date.now()) {
      bridge.scheduleReminder(reqCode, triggerMs, title, "Recordatorio programado en LeoraNotas");
    }
    $("rem-title").value = "";
    renderReminders();
    toast("Recordatorio programado ⏰");
  }

  function renderReminders() {
    const list = $("rem-list");
    list.innerHTML = "";
    if (!store.reminders.length) {
      list.innerHTML = '<div class="empty">Sin recordatorios pendientes.</div>';
      return;
    }
    store.reminders.forEach((r) => {
      const el = document.createElement("div");
      el.className = "rem-card" + (r.done ? " done" : "");
      el.innerHTML = `
        <button class="rem-chk" type="button">${r.done ? "✓" : ""}</button>
        <div class="rem-info">
          <div class="rem-name">${esc(r.title)}</div>
          <div class="rem-meta">⏰ ${esc(r.whenLabel)}</div>
        </div>
        <button class="ghost-btn danger" type="button">🗑</button>`;
      el.querySelector(".rem-chk").onclick = () => {
        r.done = !r.done;
        if (r.done && bridge) bridge.cancelReminder(r.reqCode);
        saveStore();
        renderReminders();
      };
      el.querySelector(".danger").onclick = () => {
        if (bridge) bridge.cancelReminder(r.reqCode);
        store.reminders = store.reminders.filter((x) => x.id !== r.id);
        saveStore();
        renderReminders();
      };
      list.appendChild(el);
    });
  }

  function renderAll() {
    renderFolders();
    renderNotes();
    renderVoices();
    renderReminders();
  }

  function esc(s) {
    return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  }

  // Wire controls
  document.querySelectorAll(".tab").forEach((b) => { b.onclick = () => switchTab(b.dataset.tab); });
  $("btn-primary-add").onclick = () => openEditor(null);
  $("note-search").oninput = renderNotes;
  $("ed-back").onclick = closeEditor;
  $("ed-title").oninput = persistEditing;
  $("ed-body").oninput = persistEditing;
  $("ed-folder").onchange = persistEditing;
  $("ed-pin").onclick = () => {
    const n = store.notes.find((x) => x.id === editingId);
    if (!n) return;
    n.pinned = !n.pinned;
    $("ed-pin").classList.toggle("on", n.pinned);
    saveStore();
    toast(n.pinned ? "Nota fijada" : "Nota desfijada");
  };
  $("ed-check").onclick = () => {
    const b = $("ed-body");
    b.value += (b.value && !b.value.endsWith("\n") ? "\n" : "") + "- [ ] ";
    b.focus();
    persistEditing();
  };
  $("ed-share").onclick = () => {
    persistEditing();
    const n = store.notes.find((x) => x.id === editingId);
    if (n && bridge) bridge.shareText(n.title, n.body);
  };
  $("ed-del").onclick = () => {
    if (!editingId) return;
    store.notes = store.notes.filter((x) => x.id !== editingId);
    saveStore();
    editingId = null;
    $("editor-sheet").classList.add("hidden");
    renderFolders();
    renderNotes();
    toast("Nota eliminada");
  };
  $("btn-rec").onclick = toggleRecord;
  $("btn-add-rem").onclick = addReminder;
  window.__onAndroidBack = () => { if (editingId) closeEditor(); };

  // Default reminder datetime = +30 min
  const d30 = new Date(Date.now() + 30 * 60000);
  d30.setMinutes(d30.getMinutes() - d30.getTimezoneOffset());
  $("rem-when").value = d30.toISOString().slice(0, 16);

  loadStore();
  renderAll();
})();
