"use strict";
const $ = (id) => document.getElementById(id);
const LABELS = {
  ringkasan: "Ringkasan",
  deteksi: "Deteksi bahasa",
  batch: "Analisis massal",
  suara: "Laboratorium suara",
  riwayat: "Riwayat pengujian",
  korpus: "Eksplorasi korpus",
  evaluasi: "Evaluasi model",
  panduan: "Dokumentasi",
};
const CONTOH = [
  ["Jawa", "Sesuk aku arep tuku sepatu anyar ing mall cedhak omahku."],
  ["Sunda", "Isukan abdi badé mésér sapatu énggal di mall caket imah."],
  ["Minang", "Beko ambo nak mambali sapatu baru di mall dakek rumah."],
  ["Batak", "Marsogot ahu naeng manuhor sapatu imbaru di mall jonok jabu."],
  ["Bugis", "Esso ri uwamasei mallei sapatu baru ri mall macawa bola."],
  ["Bali", "Benjang titiang jagi meli sapatu anyar ring mall nampek umah."],
  ["Madura", "Laggu' sengko' arep mellé sapatu anyar e mall sempet romah."],
  ["Banjar", "Isuk ulun handak mambali sapatu hanyar di mall parak rumah."],
  ["Indonesia", "Besok saya akan membeli sepatu baru di mall dekat rumah."],
];
let lastResult = null,
  batchResults = [],
  corpusPage = 1,
  corpusRequest = 0,
  detectRequest = 0,
  translationRequest = 0,
  segmentRequest = 0;
let history = [];
try {
  const saved = JSON.parse(localStorage.getItem("nusabahasa-history") || "[]");
  if (Array.isArray(saved))
    history = saved
      .filter(
        (r) =>
          r &&
          typeof r.teks === "string" &&
          typeof r.bahasa === "string" &&
          Number.isFinite(r.keyakinan) &&
          Number.isFinite(r.waktu),
      )
      .slice(0, 100);
} catch (_) {}
const percent = (value) =>
  Number.isFinite(value)
    ? new Intl.NumberFormat("id-ID", {
        style: "percent",
        maximumFractionDigits: 1,
      }).format(value)
    : "—";
const number = (value) => new Intl.NumberFormat("id-ID").format(value || 0);
function node(tag, text, className) {
  const el = document.createElement(tag);
  if (text !== undefined) el.textContent = text;
  if (className) el.className = className;
  return el;
}
function showError(id, message) {
  $(id).textContent = message || "";
  $(id).hidden = !message;
}
let toastTimer;
function toast(message) {
  clearTimeout(toastTimer);
  $("toast").textContent = message;
  $("toast").hidden = false;
  toastTimer = setTimeout(() => ($("toast").hidden = true), 4000);
}
async function api(path, body) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 60000);
  try {
    const response = await fetch(path, {
      signal: controller.signal,
      ...(body === undefined
        ? {}
        : {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(body),
          }),
    });
    let data;
    try {
      data = await response.json();
    } catch (_) {
      throw new Error("Respons server tidak valid.");
    }
    if (!response.ok)
      throw new Error(data.error || `Permintaan gagal (${response.status}).`);
    return data;
  } catch (error) {
    if (error.name === "AbortError")
      throw new Error("Waktu permintaan habis. Coba kembali.");
    throw error;
  } finally {
    clearTimeout(timer);
  }
}
const pendingButtons = new Map();
async function busy(id, action) {
  const button = $(id);
  const pending = pendingButtons.get(id) || {
    count: 0,
    text: button.textContent,
  };
  pending.count++;
  pendingButtons.set(id, pending);
  button.disabled = true;
  button.textContent = "Memproses…";
  try {
    return await action();
  } finally {
    pending.count--;
    if (pending.count === 0) {
      button.disabled = false;
      button.textContent = pending.text;
      pendingButtons.delete(id);
    }
  }
}
function download(name, content, type = "application/json") {
  const url = URL.createObjectURL(new Blob([content], { type }));
  const a = node("a");
  a.href = url;
  a.download = name;
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
function jsonDownload(name, value) {
  download(name, JSON.stringify(value, null, 2));
}
function emptyTable(id, message, cols) {
  const td = node("td", message, "table-empty");
  td.colSpan = cols;
  const tr = node("tr");
  tr.append(td);
  $(id).replaceChildren(tr);
}
function cellRow(values) {
  const row = node("tr");
  values.forEach((v) => {
    const td = node("td");
    if (v instanceof Node) td.append(v);
    else td.textContent = v;
    row.append(td);
  });
  return row;
}
function setView() {
  const key = location.hash.slice(1);
  const view = Object.hasOwn(LABELS, key) ? key : "ringkasan";
  document
    .querySelectorAll(".view")
    .forEach((el) => (el.hidden = el.id !== `view-${view}`));
  document.querySelectorAll("[data-view]").forEach((el) => {
    el.classList.toggle("active", el.dataset.view === view);
    if (el.dataset.view === view) el.setAttribute("aria-current", "page");
    else el.removeAttribute("aria-current");
  });
  $("breadcrumb-title").textContent = LABELS[view];
  $("menu-toggle").setAttribute("aria-expanded", "false");
  document.querySelector(".sidebar").classList.remove("open");
  if (view === "korpus") loadCorpus();
  if (view === "riwayat") renderHistory();
}
window.addEventListener("hashchange", setView);
$("menu-toggle").onclick = () => {
  const open = document.querySelector(".sidebar").classList.toggle("open");
  $("menu-toggle").setAttribute("aria-expanded", String(open));
};
function stats(id, data) {
  $(id).replaceChildren(
    ...data.map(([label, value, foot, icon]) => {
      const card = node("div", undefined, "stat-card"),
        heading = node("div", undefined, "stat-heading");
      heading.append(node("span", label), node("span", icon, "stat-icon"));
      const f = node("div", foot, "stat-foot");
      card.append(heading, node("div", value, "stat-value"), f);
      return card;
    }),
  );
}
async function loadDashboard() {
  try {
    const data = await api("/api/dashboard"),
      info = data.info,
      metrics = data.metrik;
    $("server-status").textContent = info.siap
      ? "Model siap digunakan"
      : "Model belum dilatih";
    stats("summary-stats", [
      [
        "Bahasa teridentifikasi",
        number(info.jumlah_kelas),
        "8 daerah + 1 bahasa nasional",
        "文",
      ],
      [
        "Total data korpus",
        number(info.n_data),
        "Kalimat berlabel · demonstrasi",
        "▤",
      ],
      [
        "Akurasi validasi silang",
        percent(info.akurasi_cv),
        "Nested CV · 5 lipatan per grup",
        "↗",
      ],
      [
        "Akurasi data uji",
        percent(info.akurasi_holdout),
        "Hold-out independen per grup",
        "◎",
      ],
    ]);
    const distribution = metrics?.distribusi || {};
    const max = Math.max(1, ...Object.values(distribution));
    $("distribution-chart").replaceChildren(
      ...Object.entries(distribution).map(([label, count]) => {
        const col = node("div", undefined, "chart-col"),
          bar = node("div", undefined, "chart-bar");
        bar.style.height = `${(count / max) * 78}%`;
        bar.append(node("span", number(count)));
        col.append(bar, node("small", label));
        return col;
      }),
    );
    $("group-count").textContent =
      `${number(info.n_data)} kalimat · ${metrics ? number(info.n_data / info.jumlah_kelas) : "—"} grup paralel`;
    for (const item of data.bahasa) {
      const option = node("option", item.bahasa);
      option.value = item.bahasa;
      $("corpus-language").append(option);
    }
    renderEvaluation(data);
  } catch (error) {
    $("server-status").textContent = "Server tidak tersedia";
    toast(error.message);
  }
}
function renderEvaluation(data) {
  const m = data.metrik,
    exp = data.eksperimen;
  if (!m) {
    emptyTable("experiment-results", "Latih model: python train.py", 4);
    return;
  }
  stats("evaluation-stats", [
    [
      "Akurasi hold-out",
      percent(m.holdout.akurasi),
      `${m.n_uji} kalimat uji`,
      "◎",
    ],
    [
      "Macro-F1 hold-out",
      percent(m.holdout.macro_f1),
      "Rata-rata setara tiap bahasa",
      "▥",
    ],
    [
      "Akurasi nested CV",
      percent(m.cross_validation.akurasi),
      "5 lipatan luar · 3 lipatan internal",
      "↗",
    ],
    [
      "Macro-F1 nested CV",
      percent(m.cross_validation.macro_f1),
      "Prediksi di luar lipatan latih",
      "✦",
    ],
  ]);
  if (exp) {
    $("experiment-method").textContent = exp.metode;
    $("experiment-results").replaceChildren(
      ...exp.hasil.map((r) =>
        cellRow([
          r.nama,
          percent(r.akurasi),
          percent(r.macro_f1),
          `${r.durasi_detik.toLocaleString("id-ID")} dtk`,
        ]),
      ),
    );
  } else
    emptyTable(
      "experiment-results",
      "Jalankan python experiments.py untuk menghasilkan perbandingan.",
      4,
    );
  const matrix = node("table", undefined, "matrix"),
    head = node("thead"),
    hr = node("tr");
  hr.append(node("th", "Aktual ↓"));
  m.matriks_kebingungan.label.forEach((l) => hr.append(node("th", l)));
  head.append(hr);
  matrix.append(head);
  const body = node("tbody");
  m.matriks_kebingungan.nilai.forEach((row, i) => {
    const tr = node("tr");
    tr.append(node("th", m.matriks_kebingungan.label[i]));
    row.forEach((n, j) =>
      tr.append(
        node("td", n, n > 0 ? (i === j ? "positive" : "off-diagonal") : ""),
      ),
    );
    body.append(tr);
  });
  matrix.append(body);
  $("confusion-matrix").replaceChildren(matrix);
  const per = m.holdout.per_kelas || {};
  $("class-metrics").replaceChildren(
    ...m.matriks_kebingungan.label.map((l) => {
      const r = per[l];
      return cellRow([
        l,
        percent(r?.precision),
        percent(r?.recall),
        percent(r?.["f1-score"]),
        r?.support ?? "—",
      ]);
    }),
  );
  const errors = m.cross_validation.kesalahan || [];
  $("error-analysis").replaceChildren(
    ...errors.map((r) => {
      const div = node("div", undefined, "segment");
      div.append(
        node("strong", `${r.aktual} → ${r.prediksi}`),
        node("p", r.teks),
      );
      return div;
    }),
  );
  if (!errors.length)
    $("error-analysis").append(
      node(
        "p",
        "Tidak ada kesalahan pada split ini. Tetap perlukan evaluasi di luar domain.",
        "helper",
      ),
    );
}
function invalidate() {
  detectRequest++;
  translationRequest++;
  segmentRequest++;
  lastResult = null;
  $("isi").hidden = true;
  $("kosong").hidden = false;
  $("preprocessing-card").hidden = true;
  $("segment-card").hidden = true;
  $("terjemahan-hasil").hidden = true;
  showError("error", "");
  $("hitung").textContent = `${number($("teks").value.length)} / 5.000`;
}
function fillText(text, run = false) {
  $("teks").value = text;
  invalidate();
  location.hash = "deteksi";
  if (run) detect();
}
function saveHistory(result) {
  history.unshift({
    teks: result.teks,
    bahasa: result.bahasa,
    keyakinan: result.keyakinan,
    waktu: Date.now(),
  });
  history = history.slice(0, 100);
  try {
    localStorage.setItem("nusabahasa-history", JSON.stringify(history));
  } catch (_) {
    toast(
      "Penyimpanan browser tidak tersedia. Riwayat hanya bertahan selama sesi ini.",
    );
  }
}
function renderResult(result) {
  lastResult = result;
  $("kosong").hidden = true;
  $("isi").hidden = false;
  $("bahasa").textContent = result.bahasa;
  $("wilayah").textContent = result.wilayah;
  $("keyakinan").textContent = percent(result.keyakinan);
  showError("peringatan", result.peringatan);
  $("terjemahan-hasil").hidden = true;
  showError("terjemahan-error", "");
  $("probabilities").replaceChildren(
    ...(result.analisis?.distribusi || result.top).map((r) => {
      const row = node("div", undefined, "prob-row"),
        track = node("div", undefined, "prob-track"),
        fill = node("div", undefined, "prob-fill");
      fill.style.width = `${r.keyakinan * 100}%`;
      track.append(fill);
      row.append(
        node("span", r.bahasa),
        track,
        node("span", percent(r.keyakinan)),
      );
      return row;
    }),
  );
  $("kata-kunci").replaceChildren(
    ...result.kata_kunci.map((t) => node("span", t, "chip")),
  );
  if (!result.kata_kunci.length) {
    $("kata-kunci").append(
      node("span", "Tidak ada fitur kata positif yang dikenal.", "helper"),
    );
  }
  const analysis = result.analisis;
  $("preprocessing-card").hidden = !analysis;
  if (analysis) {
    $("normalized").textContent = result.teks_bersih;
    $("oov-badge").textContent = `OOV ${percent(analysis.rasio_oov)}`;
    $("tokens").replaceChildren(
      ...analysis.token.map((t) => node("span", t, "chip")),
    );
    $("oov-detail").textContent =
      `${analysis.jumlah_token} token · Kata di luar kosakata: ${analysis.oov.join(", ") || "tidak ada"}. N-gram karakter tetap membantu mengenali pola kata baru.`;
  }
}
async function detect() {
  const text = $("teks").value.trim();
  showError("error", "");
  if (!text) {
    showError("error", "Masukkan teks terlebih dahulu.");
    $("teks").focus();
    return;
  }
  const id = ++detectRequest;
  translationRequest++;
  await busy("deteksi", async () => {
    try {
      const result = await api("/api/deteksi", { teks: text });
      if (id !== detectRequest || text !== $("teks").value.trim()) return;
      renderResult(result);
      saveHistory(result);
    } catch (e) {
      if (id === detectRequest) showError("error", e.message);
    }
  });
}
$("teks").addEventListener("input", invalidate);
$("teks").addEventListener("keydown", (e) => {
  if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
    e.preventDefault();
    if (!$("deteksi").disabled) detect();
  }
});
$("deteksi").onclick = detect;
$("bersihkan").onclick = () => {
  $("teks").value = "";
  invalidate();
  $("teks").focus();
};
$("quick-detect").onclick = () => fillText($("quick-text").value, true);
document.querySelectorAll("[data-quick]").forEach(
  (el) =>
    (el.onclick = () => {
      $("quick-text").value = el.dataset.quick;
    }),
);
CONTOH.forEach(([label, text]) => {
  const button = node("button", label, "chip");
  button.type = "button";
  button.onclick = () => fillText(text, true);
  $("contoh-list").append(button);
});
$("acak").onclick = () =>
  fillText(CONTOH[Math.floor(Math.random() * CONTOH.length)][1], true);
$("export-result").onclick = () => {
  if (lastResult) jsonDownload("hasil-deteksi.json", lastResult);
};
$("terjemahkan").onclick = async () => {
  if (!lastResult) return;
  const result = lastResult,
    id = ++translationRequest;
  showError("terjemahan-error", "");
  await busy("terjemahkan", async () => {
    try {
      const r = await api("/api/terjemahkan", {
        teks: result.teks,
        bahasa: result.bahasa,
        online: $("online").checked,
      });
      if (id !== translationRequest || lastResult !== result) return;
      $("terjemahan-hasil").hidden = false;
      $("terjemahan-teks").textContent = r.terjemahan;
      $("terjemahan-metode").textContent = `Metode: ${r.metode}`;
      $("terjemahan-catatan").textContent = r.catatan;
    } catch (e) {
      if (id === translationRequest) showError("terjemahan-error", e.message);
    }
  });
};
$("online").onchange = () => {
  translationRequest++;
  $("terjemahan-hasil").hidden = true;
};
$("analisis-segmen").onclick = async () => {
  const text = $("teks").value.trim(),
    id = ++segmentRequest;
  showError("error", "");
  await busy("analisis-segmen", async () => {
    try {
      const data = await api("/api/segmen", { teks: text });
      if (id !== segmentRequest) return;
      $("segment-card").hidden = false;
      $("segments").replaceChildren(
        ...data.hasil.map((r) => {
          const div = node("div", undefined, "segment");
          div.append(
            node("strong", r.error || `${r.bahasa} · ${percent(r.keyakinan)}`),
            node("p", r.teks),
          );
          if (r.peringatan) div.append(node("p", r.peringatan, "helper"));
          return div;
        }),
      );
    } catch (e) {
      if (id === segmentRequest) showError("error", e.message);
    }
  });
};
let batchRequest = 0;
function invalidateBatch() {
  batchRequest++;
  batchResults = [];
  $("batch-export").disabled = true;
  $("batch-summary").hidden = true;
  emptyTable(
    "batch-results",
    "Input berubah. Jalankan analisis untuk hasil terbaru.",
    5,
  );
}
$("batch-text").addEventListener("input", invalidateBatch);
$("batch-run").onclick = async () => {
  const id = ++batchRequest;
  showError("batch-error", "");
  batchResults = [];
  $("batch-export").disabled = true;
  $("batch-summary").hidden = true;
  emptyTable("batch-results", "Memproses…", 5);
  const list = $("batch-text")
    .value.split(/\r?\n/)
    .map((t) => t.trim())
    .filter(Boolean);
  await busy("batch-run", async () => {
    try {
      const data = await api("/api/batch", { daftar: list });
      if (id !== batchRequest) return;
      batchResults = data.hasil;
      $("batch-results").replaceChildren(
        ...batchResults.map((r) =>
          cellRow([
            r.nomor,
            r.teks,
            r.bahasa || "—",
            percent(r.keyakinan),
            r.error || r.peringatan || "Selesai",
          ]),
        ),
      );
      $("batch-summary").hidden = false;
      $("batch-summary").textContent =
        `${data.total} baris diproses · ${batchResults.filter((r) => !r.error).length} berhasil · ${batchResults.filter((r) => r.error).length} tidak valid`;
      $("batch-export").disabled = false;
    } catch (e) {
      if (id !== batchRequest) return;
      showError("batch-error", e.message);
      emptyTable(
        "batch-results",
        "Belum ada hasil. Perbaiki input dan coba lagi.",
        5,
      );
    }
  });
};
$("batch-file").onchange = async (e) => {
  const f = e.target.files[0];
  if (!f) return;
  try {
    if (f.size > 100 * 1024) throw new Error("Ukuran berkas maksimal 100 KB.");
    if (!f.name.toLowerCase().endsWith(".txt"))
      throw new Error("Pilih berkas .txt UTF-8.");
    $("batch-text").value = await f.text();
    invalidateBatch();
    showError("batch-error", "");
    toast("Berkas diimpor. Klik Analisis semua.");
  } catch (err) {
    showError("batch-error", err.message);
  }
  e.target.value = "";
};
function csvCell(value) {
  let text = String(value ?? "");
  if (/^[\s]*[=+@\-]/.test(text)) text = "'" + text;
  return '"' + text.replaceAll('"', '""') + '"';
}
$("batch-export").onclick = () =>
  download(
    "hasil-massal.csv",
    "\uFEFF" +
      [
        ["nomor", "teks", "bahasa", "keyakinan", "catatan"],
        ...batchResults.map((r) => [
          r.nomor,
          r.teks,
          r.bahasa,
          r.keyakinan,
          r.error || r.peringatan || "",
        ]),
      ]
        .map((r) => r.map(csvCell).join(","))
        .join("\r\n"),
    "text/csv;charset=utf-8",
  );
async function loadCorpus() {
  const id = ++corpusRequest;
  try {
    const q = new URLSearchParams({
      halaman: corpusPage,
      bahasa: $("corpus-language").value,
      cari: $("corpus-search").value,
    });
    const data = await api(`/api/korpus?${q}`);
    if (id !== corpusRequest) return;
    $("corpus-total").textContent = `${number(data.total)} kalimat`;
    $("corpus-page").textContent =
      `Halaman ${corpusPage} / ${Math.max(1, Math.ceil(data.total / 12))}`;
    $("corpus-prev").disabled = corpusPage <= 1;
    $("corpus-next").disabled = corpusPage * 12 >= data.total;
    $("corpus-results").replaceChildren(
      ...data.data.map((r) => {
        const button = node("button", "Uji ↗", "text-button");
        button.onclick = () => fillText(r.teks, true);
        return cellRow([
          String(r.id).padStart(3, "0"),
          r.teks,
          node("span", r.bahasa, "tag"),
          r.grup,
          button,
        ]);
      }),
    );
    if (!data.data.length)
      emptyTable("corpus-results", "Tidak ada kalimat yang sesuai.", 5);
  } catch (e) {
    if (id === corpusRequest) emptyTable("corpus-results", e.message, 5);
  }
}
let searchTimer;
$("corpus-search").oninput = () => {
  corpusRequest++;
  clearTimeout(searchTimer);
  searchTimer = setTimeout(() => {
    corpusPage = 1;
    loadCorpus();
  }, 250);
};
$("corpus-language").onchange = () => {
  corpusPage = 1;
  loadCorpus();
};
$("corpus-prev").onclick = () => {
  corpusPage = Math.max(1, corpusPage - 1);
  loadCorpus();
};
$("corpus-next").onclick = () => {
  corpusPage++;
  loadCorpus();
};
function renderHistory() {
  $("history-results").replaceChildren(
    ...history.map((r) => {
      const button = node("button", "Uji ulang ↗", "text-button");
      button.onclick = () => fillText(r.teks, true);
      return cellRow([
        new Date(r.waktu).toLocaleString("id-ID"),
        r.teks,
        node("span", r.bahasa, "tag"),
        percent(r.keyakinan),
        button,
      ]);
    }),
  );
  if (!history.length)
    emptyTable(
      "history-results",
      "Belum ada riwayat. Mulai deteksi bahasa untuk mencatat pengujian.",
      5,
    );
}
$("history-export").onclick = () =>
  jsonDownload("riwayat-nusabahasa.json", history);
$("history-clear").onclick = () => {
  history = [];
  try {
    localStorage.removeItem("nusabahasa-history");
  } catch (_) {}
  renderHistory();
  toast("Riwayat pengujian dihapus.");
};
$("speech-copy").onclick = () => {
  $("speech-hypothesis").value = $("teks").value;
  toast("Teks detektor disalin ke kolom ASR.");
};
$("speech-evaluate").onclick = async () => {
  showError("speech-error", "");
  await busy("speech-evaluate", async () => {
    try {
      const data = await api("/api/evaluasi-suara", {
        referensi: $("speech-reference").value,
        hipotesis: $("speech-hypothesis").value,
      });
      $("speech-results").className = "";
      $("speech-results").replaceChildren(
        ...[
          [
            "Word Error Rate",
            data.wer,
            `${data.edit_kata} edit / ${data.jumlah_kata} kata referensi`,
          ],
          [
            "Character Error Rate",
            data.cer,
            `${data.edit_karakter} edit / ${data.jumlah_karakter} karakter referensi`,
          ],
        ].map(([label, value, detail]) => {
          const el = node("div", undefined, "speech-stat");
          el.append(
            node("h3", label),
            node("div", percent(value), "speech-score"),
            node("p", detail),
          );
          return el;
        }),
      );
    } catch (e) {
      showError("speech-error", e.message);
    }
  });
};
const SpeechAPI = window.SpeechRecognition || window.webkitSpeechRecognition;
let recognition = null,
  listening = false;
if (!SpeechAPI || !window.isSecureContext) {
  $("mic").disabled = true;
  $("mic-status").textContent =
    "Mikrofon memerlukan Chrome/Edge dan HTTPS atau localhost.";
}
$("mic").onclick = () => {
  if (listening && recognition) {
    recognition.stop();
    return;
  }
  if (!SpeechAPI) return;
  recognition = new SpeechAPI();
  recognition.lang = $("mic-bahasa").value;
  recognition.continuous = true;
  recognition.interimResults = true;
  let hadError = false,
    gotText = false;
  $("mic").disabled = true;
  recognition.onstart = () => {
    listening = true;
    $("mic").disabled = false;
    $("mic").textContent = "■ Berhenti merekam";
    $("mic").setAttribute("aria-pressed", "true");
    $("mic-bahasa").disabled = true;
    $("mic-status").textContent = "Mendengarkan… klik berhenti jika selesai.";
  };
  recognition.onresult = (event) => {
    let final = "",
      interim = "";
    for (let i = event.resultIndex; i < event.results.length; i++) {
      const t = event.results[i][0].transcript;
      if (event.results[i].isFinal) final += t + " ";
      else interim += t;
    }
    if (final.trim()) {
      $("teks").value = ($("teks").value.trim() + " " + final.trim())
        .trim()
        .slice(0, 5000);
      invalidate();
      gotText = true;
    }
    $("mic-status").textContent = interim
      ? `Mendengar: ${interim}`
      : "Mendengarkan…";
  };
  recognition.onerror = (event) => {
    hadError = true;
    $("mic-status").textContent =
      {
        "not-allowed": "Izin mikrofon ditolak. Aktifkan izin browser.",
        network: "Layanan ASR memerlukan koneksi internet.",
        "no-speech": "Tidak ada suara terdeteksi.",
      }[event.error] || `Pengenalan suara gagal: ${event.error}`;
  };
  recognition.onend = () => {
    listening = false;
    $("mic").disabled = false;
    $("mic").textContent = "♬ Rekam suara";
    $("mic").setAttribute("aria-pressed", "false");
    $("mic-bahasa").disabled = false;
    if (!hadError)
      $("mic-status").textContent = gotText
        ? "Transkripsi ditambahkan. Tinjau teks, lalu klik Deteksi bahasa."
        : "Belum ada teks tertangkap. Coba lagi.";
  };
  try {
    recognition.start();
  } catch (_) {
    $("mic").disabled = false;
    $("mic-status").textContent = "Mikrofon sedang sibuk. Coba kembali.";
  }
};
setView();
loadDashboard();
invalidate();
const initial = new URLSearchParams(location.search);
if (initial.get("teks")) {
  fillText(initial.get("teks").slice(0, 5000));
  $("online").checked = initial.get("online") === "1";
  detect().then(() => {
    if (initial.get("terjemahkan") === "1" && lastResult)
      $("terjemahkan").click();
  });
}
