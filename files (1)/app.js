/**
 * SafeChat Room — Frontend JavaScript
 * Polling-based real-time chat, message rendering, filter feedback
 */

// ============================================================
// STATE
// ============================================================
const State = {
  username: null,
  avatarColor: null,
  userId: null,
  lastMessageId: null,
  pollInterval: null,
  statsInterval: null,
  toastTimeout: null,
  isJoined: false,
  onlineCount: 1,
};

// ============================================================
// JOIN
// ============================================================
async function joinChat() {
  const input = document.getElementById("username-input");
  const errorEl = document.getElementById("join-error");
  const username = input.value.trim();

  if (!username) {
    showError(errorEl, "Masukkan username terlebih dahulu");
    return;
  }
  if (username.length > 20) {
    showError(errorEl, "Username maksimal 20 karakter");
    return;
  }

  const btn = document.getElementById("join-btn");
  btn.disabled = true;
  btn.textContent = "Bergabung...";
  errorEl.classList.add("hidden");

  try {
    const res = await fetch("/api/join", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username }),
    });
    const data = await res.json();

    if (!data.success) {
      showError(errorEl, data.error);
      btn.disabled = false;
      btn.textContent = "Masuk ke Ruangan →";
      return;
    }

    State.username = data.username;
    State.avatarColor = data.avatar_color;
    State.userId = data.user_id;
    State.isJoined = true;

    // Update UI
    document.getElementById("sidebar-username").textContent = data.username;
    const av = document.getElementById("sidebar-avatar");
    av.style.background = data.avatar_color;
    av.textContent = data.username[0].toUpperCase();

    // Switch views
    document.getElementById("join-screen").classList.add("hidden");
    document.getElementById("app").classList.remove("hidden");

    // Load messages & start polling
    await loadMessages(true);
    startPolling();
    startStatsPolling();
    document.getElementById("message-input").focus();

  } catch (e) {
    showError(errorEl, "Gagal terhubung ke server");
    btn.disabled = false;
    btn.textContent = "Masuk ke Ruangan →";
  }
}

// ============================================================
// SEND MESSAGE
// ============================================================
async function sendMessage() {
  if (!State.isJoined) return;
  const input = document.getElementById("message-input");
  const text = input.value.trim();
  if (!text) return;

  const sendBtn = document.getElementById("send-btn");
  sendBtn.disabled = true;

  try {
    const res = await fetch("/api/send", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text }),
    });
    const data = await res.json();

    if (data.success) {
      input.value = "";
      updateCharCount(0);
      renderMessage(data.message);
      scrollToBottom();

      // Update last filter info panel
      updateFilterInfo(data.message);

      // Show toast if filtered
      if (data.message.is_filtered) {
        const leetNote = data.message.leet_detected ? " (termasuk leet-speak)" : "";
        showFilterToast(`${data.message.toxic_count} kata tidak pantas telah disensor${leetNote}`);
      }

      // Update lastMessageId for polling
      State.lastMessageId = data.message.id;
    }
  } catch (e) {
    console.error("Send error:", e);
  } finally {
    sendBtn.disabled = false;
    input.focus();
  }
}

// ============================================================
// LOAD / POLL MESSAGES
// ============================================================
async function loadMessages(initial = false) {
  try {
    const url = initial
      ? "/api/messages"
      : `/api/messages?after_id=${State.lastMessageId || ""}`;

    const res = await fetch(url);
    const data = await res.json();
    const msgs = data.messages || [];

    if (msgs.length === 0) return;

    // Remove welcome banner on first real message load
    const welcome = document.querySelector(".welcome-banner");
    if (welcome && msgs.length > 0) welcome.remove();

    msgs.forEach((msg) => {
      // Avoid duplicates
      if (document.querySelector(`[data-id="${msg.id}"]`)) return;
      renderMessage(msg);
    });

    if (msgs.length > 0) {
      State.lastMessageId = msgs[msgs.length - 1].id;
      scrollToBottom();
    }
  } catch (e) {
    console.error("Poll error:", e);
  }
}

function startPolling() {
  State.pollInterval = setInterval(() => loadMessages(false), 1500);
}

function startStatsPolling() {
  fetchStats();
  State.statsInterval = setInterval(fetchStats, 5000);
}

async function fetchStats() {
  try {
    const res = await fetch("/api/stats");
    const d = await res.json();
    setText("stat-words", d.total_words_in_table?.toLocaleString() ?? "—");
    setText("stat-msgs", d.total_messages_processed?.toLocaleString() ?? "—");
    setText("stat-filtered", d.total_words_filtered?.toLocaleString() ?? "—");
    setText("stat-leet", d.total_leet_patterns?.toLocaleString() ?? "—");
  } catch (e) {}
}

// ============================================================
// RENDER
// ============================================================
function renderMessage(msg) {
  const area = document.getElementById("messages-area");

  // Remove welcome banner
  const wb = area.querySelector(".welcome-banner");
  if (wb) wb.remove();

  const el = document.createElement("div");
  el.setAttribute("data-id", msg.id);

  if (msg.type === "system") {
    el.className = "msg-system";
    el.innerHTML = `<span class="msg-system-text">${escHtml(msg.text)}</span>`;
  } else {
    el.className = "msg-item" + (msg.is_filtered ? " filtered" : "");
    const initials = msg.username[0].toUpperCase();
    const leetBadge = msg.leet_detected
      ? `<span class="msg-leet-badge">🔢 leet-speak</span>`
      : "";
    const filteredBadge = msg.is_filtered
      ? `<span class="msg-filtered-badge">🔍 ${msg.toxic_count} disensor</span>${leetBadge}`
      : "";

    el.innerHTML = `
      <div class="msg-avatar" style="background:${escHtml(msg.avatar_color)}">${escHtml(initials)}</div>
      <div class="msg-body">
        <div class="msg-header">
          <span class="msg-username" style="color:${escHtml(msg.avatar_color)}">${escHtml(msg.username)}</span>
          <span class="msg-time">${escHtml(msg.timestamp)}</span>
          ${filteredBadge}
        </div>
        <div class="msg-text">${escHtml(msg.text)}</div>
      </div>
    `;
  }
  area.appendChild(el);
}

// ============================================================
// FILTER INFO PANEL
// ============================================================
function updateFilterInfo(msg) {
  if (!msg || msg.type === "system") return;
  setText("fi-tokens", msg.tokens_checked ?? "—");
  setText("fi-toxic", msg.toxic_count ?? "0");
  const statusEl = document.getElementById("fi-status");
  const leetEl = document.getElementById("fi-leet");
  if (msg.is_filtered) {
    statusEl.innerHTML = '<span style="color:var(--amber)">⚠ Disensor</span>';
  } else {
    statusEl.innerHTML = '<span style="color:var(--green)">✓ Bersih</span>';
  }
  if (leetEl) {
    if (msg.leet_detected) {
      leetEl.innerHTML = '<span style="color:var(--red)">⚠ Terdeteksi</span>';
    } else {
      leetEl.innerHTML = '<span style="color:var(--text-muted)">—</span>';
    }
  }
}

function showFilterToast(text) {
  const toast = document.getElementById("filter-toast");
  document.getElementById("filter-toast-text").textContent = text;
  toast.classList.remove("hidden");
  clearTimeout(State.toastTimeout);
  State.toastTimeout = setTimeout(() => toast.classList.add("hidden"), 3500);
}

// ============================================================
// ADMIN
// ============================================================
async function adminAddWord() {
  const word = document.getElementById("admin-word").value.trim();
  if (!word) return;
  const res = await fetch("/api/admin/add-word", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ word }),
  });
  const d = await res.json();
  showAdminMsg(d.message, d.success);
  if (d.success) {
    document.getElementById("admin-word").value = "";
    fetchStats();
  }
}

async function adminRemoveWord() {
  const word = document.getElementById("admin-word").value.trim();
  if (!word) return;
  const res = await fetch("/api/admin/remove-word", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ word }),
  });
  const d = await res.json();
  showAdminMsg(d.message, d.success);
  if (d.success) {
    document.getElementById("admin-word").value = "";
    fetchStats();
  }
}

function showAdminMsg(text, ok) {
  const el = document.getElementById("admin-msg");
  el.textContent = text;
  el.style.color = ok ? "var(--green)" : "var(--red)";
  el.classList.remove("hidden");
  setTimeout(() => el.classList.add("hidden"), 3000);
}

// ============================================================
// LEAVE
// ============================================================
async function leaveChat() {
  clearInterval(State.pollInterval);
  clearInterval(State.statsInterval);
  try {
    await fetch("/api/leave", { method: "POST" });
  } catch (e) {}
  State.isJoined = false;
  document.getElementById("app").classList.add("hidden");
  document.getElementById("join-screen").classList.remove("hidden");
  document.getElementById("username-input").value = "";
  document.getElementById("messages-area").innerHTML = `
    <div class="welcome-banner">
      <div class="welcome-icon">🛡️</div>
      <h3>Selamat datang di #umum</h3>
      <p>Ruang diskusi ini dilindungi oleh <strong>Auto Toxic Filter</strong> berbasis Hash Table.</p>
    </div>`;
  State.lastMessageId = null;
}

// ============================================================
// UTILS
// ============================================================
function scrollToBottom() {
  const area = document.getElementById("messages-area");
  area.scrollTop = area.scrollHeight;
}

function updateCharCount(len) {
  const el = document.getElementById("char-count");
  el.textContent = `${len}/500`;
  el.style.color = len > 450 ? "var(--amber)" : len > 480 ? "var(--red)" : "";
}

function showError(el, msg) {
  el.textContent = msg;
  el.classList.remove("hidden");
}

function setText(id, val) {
  const el = document.getElementById(id);
  if (el) el.textContent = val;
}

function escHtml(str) {
  if (!str) return "";
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

// ============================================================
// EVENT LISTENERS
// ============================================================
document.addEventListener("DOMContentLoaded", () => {
  // Enter to join
  document.getElementById("username-input").addEventListener("keydown", (e) => {
    if (e.key === "Enter") joinChat();
  });

  // Enter to send
  document.getElementById("message-input").addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  });

  // Char counter
  document.getElementById("message-input").addEventListener("input", (e) => {
    updateCharCount(e.target.value.length);
  });
});
