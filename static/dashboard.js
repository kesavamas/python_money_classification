function formatRupiah(n) {
  return "Rp " + Number(n).toLocaleString("id-ID");
}

function labelKind(label) {
  return label && label.startsWith("kertas") ? "kertas" : "logam";
}

function prettyLabel(label) {
  if (!label) return "—";
  const parts = label.split("_");
  const kind = parts[0] === "kertas" ? "Uang kertas" : "Uang logam";
  return `${kind} Rp ${Number(parts[1]).toLocaleString("id-ID")}`;
}

async function pollStats() {
  try {
    const res = await fetch("/api/stats");
    const data = await res.json();

    document.getElementById("total-value").textContent = formatRupiah(data.total_value);
    document.getElementById("count-kertas").textContent = data.total_kertas;
    document.getElementById("count-logam").textContent = data.total_logam;

    document.getElementById("detect-label").textContent = data.current_label
      ? prettyLabel(data.current_label)
      : "Menunggu deteksi…";

    setPill("pill-camera", data.camera_connected);
    setPill("pill-mqtt", data.mqtt_connected);
    setPill("pill-sensor", data.magnet_state === "on");

    document.getElementById("block-overlay").classList.toggle(
      "show",
      !data.camera_active
    );

    renderHistory(data.history);
  } catch (err) {
    setPill("pill-camera", false);
    setPill("pill-mqtt", false);
  }
}

function setPill(id, on) {
  const el = document.getElementById(id);
  el.classList.toggle("on", !!on);
}

function renderHistory(history) {
  const list = document.getElementById("history-list");

  if (!history || history.length === 0) {
    list.innerHTML = '<p class="empty">Belum ada uang terdeteksi.</p>';
    return;
  }

  list.innerHTML = history
    .map((item) => {
      const kind = item.kind || labelKind(item.label);
      return `
        <div class="receipt-row ${kind}">
          <span class="time">${item.time}</span>
          <span class="name">${prettyLabel(item.label)}</span>
          <span class="value">+${formatRupiah(item.value)}</span>
        </div>`;
    })
    .join("");
}

document.getElementById("reset-btn").addEventListener("click", async () => {
  await fetch("/api/reset", { method: "POST" });
  pollStats();
});

pollStats();
setInterval(pollStats, 1000);
