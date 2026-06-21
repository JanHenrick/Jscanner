// ---------------------------------------------------------------------------
// Tabs
// ---------------------------------------------------------------------------
const tabs = document.querySelectorAll(".tab");
const panels = {
  scan: document.getElementById("panel-scan"),
  convert: document.getElementById("panel-convert"),
};
tabs.forEach(tab => {
  tab.addEventListener("click", () => {
    tabs.forEach(t => { t.classList.remove("active"); t.setAttribute("aria-selected", "false"); });
    tab.classList.add("active");
    tab.setAttribute("aria-selected", "true");
    Object.values(panels).forEach(p => p.classList.add("hidden-panel"));
    panels[tab.dataset.tab].classList.remove("hidden-panel");
  });
});

// ---------------------------------------------------------------------------
// Toast helper
// ---------------------------------------------------------------------------
const toastEl = document.getElementById("toast");
function showToast(msg, ms = 2600) {
  toastEl.textContent = msg;
  toastEl.classList.add("show");
  clearTimeout(showToast._t);
  showToast._t = setTimeout(() => toastEl.classList.remove("show"), ms);
}

function setBusy(btn, busy) {
  const label = btn.querySelector(".btn-label");
  const spinner = btn.querySelector(".spinner");
  btn.disabled = busy;
  if (spinner) spinner.hidden = !busy;
  if (label) label.style.opacity = busy ? 0.5 : 1;
}

function showError(el, message) {
  if (!message) { el.hidden = true; el.textContent = ""; return; }
  el.hidden = false;
  el.textContent = message;
}

// ---------------------------------------------------------------------------
// SCAN PANEL
// ---------------------------------------------------------------------------
const scanDropzone = document.getElementById("scan-dropzone");
const scanFileInput = document.getElementById("scan-file-input");
const scanEmptyState = document.getElementById("scan-empty-state");
const scanPreviewWrap = document.getElementById("scan-preview-wrap");
const scanPreviewImg = document.getElementById("scan-preview-img");
const scanSweep = document.getElementById("scan-sweep");
const scanControls = document.getElementById("scan-controls");
const scanResultRow = document.getElementById("scan-result-row");
const scanErrorEl = document.getElementById("scan-error");
const scanEnhanceBtn = document.getElementById("scan-enhance-btn");
const scanRetakeBtn = document.getElementById("scan-retake-btn");
const scanDownloadImg = document.getElementById("scan-download-img");
const scanDownloadPdfBtn = document.getElementById("scan-download-pdf");
const modeSeg = document.getElementById("mode-seg");
const autocropToggle = document.getElementById("autocrop-toggle");

let scanOriginalFile = null;
let scanCurrentMode = "color";
let scanEnhancedBlob = null;

scanDropzone.addEventListener("click", () => {
  if (!scanOriginalFile) scanFileInput.click();
});
scanFileInput.addEventListener("change", e => {
  if (e.target.files.length) handleScanFile(e.target.files[0]);
});

["dragover", "dragleave", "drop"].forEach(evt => {
  scanDropzone.addEventListener(evt, e => {
    e.preventDefault();
    scanDropzone.classList.toggle("drag-over", evt === "dragover");
    if (evt === "drop" && e.dataTransfer.files.length) {
      handleScanFile(e.dataTransfer.files[0]);
    }
  });
});

function handleScanFile(file) {
  if (!file.type.startsWith("image/")) {
    showError(scanErrorEl, "Please choose an image file.");
    return;
  }
  showError(scanErrorEl, null);
  scanOriginalFile = file;
  scanEnhancedBlob = null;
  const url = URL.createObjectURL(file);
  scanPreviewImg.src = url;
  scanEmptyState.hidden = true;
  scanPreviewWrap.hidden = false;
  scanControls.hidden = false;
  scanResultRow.hidden = true;
}

modeSeg.addEventListener("click", e => {
  const btn = e.target.closest(".seg-btn");
  if (!btn) return;
  modeSeg.querySelectorAll(".seg-btn").forEach(b => b.classList.remove("active"));
  btn.classList.add("active");
  scanCurrentMode = btn.dataset.mode;
});

scanRetakeBtn.addEventListener("click", () => {
  scanOriginalFile = null;
  scanEnhancedBlob = null;
  scanFileInput.value = "";
  scanPreviewWrap.hidden = true;
  scanEmptyState.hidden = false;
  scanControls.hidden = true;
  scanResultRow.hidden = true;
  showError(scanErrorEl, null);
});

scanEnhanceBtn.addEventListener("click", async () => {
  if (!scanOriginalFile) return;
  showError(scanErrorEl, null);
  setBusy(scanEnhanceBtn, true);
  scanSweep.classList.add("active");

  const formData = new FormData();
  formData.append("image", scanOriginalFile);
  formData.append("mode", scanCurrentMode);
  formData.append("auto_crop", autocropToggle.checked ? "true" : "false");

  try {
    const resp = await fetch("/api/scan", { method: "POST", body: formData });
    if (!resp.ok) {
      const err = await resp.json().catch(() => ({}));
      throw new Error(err.error || "Could not process this image.");
    }
    const blob = await resp.blob();
    scanEnhancedBlob = blob;
    const url = URL.createObjectURL(blob);
    scanPreviewImg.src = url;
    scanDownloadImg.href = url;
    scanResultRow.hidden = false;
    showToast("Scan enhanced.");
  } catch (err) {
    showError(scanErrorEl, err.message || "Something went wrong. Please try again.");
  } finally {
    setBusy(scanEnhanceBtn, false);
    scanSweep.classList.remove("active");
  }
});

scanDownloadPdfBtn.addEventListener("click", async () => {
  if (!scanEnhancedBlob) return;
  setBusy(scanDownloadPdfBtn, true);
  try {
    const formData = new FormData();
    formData.append("file", scanEnhancedBlob, "scan.jpg");
    formData.append("target", "pdf");
    const resp = await fetch("/api/convert", { method: "POST", body: formData });
    if (!resp.ok) {
      const err = await resp.json().catch(() => ({}));
      throw new Error(err.error || "Could not create PDF.");
    }
    const blob = await resp.blob();
    triggerDownload(blob, "scan.pdf");
  } catch (err) {
    showError(scanErrorEl, err.message || "Could not create PDF.");
  } finally {
    setBusy(scanDownloadPdfBtn, false);
  }
});

function triggerDownload(blob, filename) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 4000);
}

// ---------------------------------------------------------------------------
// CONVERT PANEL
// ---------------------------------------------------------------------------
const convertDropzone = document.getElementById("convert-dropzone");
const convertFileInput = document.getElementById("convert-file-input");
const convertEmptyState = document.getElementById("convert-empty-state");
const convertFileChip = document.getElementById("convert-file-chip");
const convertFileName = document.getElementById("convert-file-name");
const convertFileClear = document.getElementById("convert-file-clear");
const convertTargetGroup = document.getElementById("convert-target-group");
const targetSeg = document.getElementById("target-seg");
const convertActionRow = document.getElementById("convert-action-row");
const convertGoBtn = document.getElementById("convert-go-btn");
const convertErrorEl = document.getElementById("convert-error");

const EXT_KIND = {
  jpg: "image", jpeg: "image", png: "image", bmp: "image", webp: "image",
  doc: "word", docx: "word",
  xls: "excel", xlsx: "excel",
  pdf: "pdf",
};
const TARGET_OPTIONS = {
  image: [["pdf", "PDF"], ["word", "Word"], ["excel", "Excel"]],
  word: [["pdf", "PDF"], ["excel", "Excel"]],
  excel: [["pdf", "PDF"], ["word", "Word"]],
  pdf: [["word", "Word"], ["excel", "Excel"]],
};
const KIND_LABEL = { image: "Image", word: "Word", excel: "Excel", pdf: "PDF" };

let convertFile = null;
let convertTarget = null;

convertDropzone.addEventListener("click", () => {
  if (!convertFile) convertFileInput.click();
});
convertFileInput.addEventListener("change", e => {
  if (e.target.files.length) handleConvertFile(e.target.files[0]);
});
["dragover", "dragleave", "drop"].forEach(evt => {
  convertDropzone.addEventListener(evt, e => {
    e.preventDefault();
    convertDropzone.classList.toggle("drag-over", evt === "dragover");
    if (evt === "drop" && e.dataTransfer.files.length) {
      handleConvertFile(e.dataTransfer.files[0]);
    }
  });
});
convertFileClear.addEventListener("click", e => {
  e.stopPropagation();
  resetConvertPanel();
});

function resetConvertPanel() {
  convertFile = null;
  convertTarget = null;
  convertFileInput.value = "";
  convertFileChip.hidden = true;
  convertEmptyState.hidden = false;
  convertTargetGroup.hidden = true;
  convertActionRow.hidden = true;
  showError(convertErrorEl, null);
}

function handleConvertFile(file) {
  const ext = file.name.split(".").pop().toLowerCase();
  const kind = EXT_KIND[ext];
  if (!kind) {
    showError(convertErrorEl, "Unsupported file type. Use an image, Word, Excel or PDF file.");
    return;
  }
  showError(convertErrorEl, null);
  convertFile = file;
  convertFileName.textContent = file.name;
  convertEmptyState.hidden = true;
  convertFileChip.hidden = false;

  targetSeg.innerHTML = "";
  TARGET_OPTIONS[kind].forEach(([key, label], idx) => {
    const btn = document.createElement("button");
    btn.className = "seg-btn" + (idx === 0 ? " active" : "");
    btn.dataset.target = key;
    btn.textContent = label;
    targetSeg.appendChild(btn);
  });
  convertTarget = TARGET_OPTIONS[kind][0][0];
  convertTargetGroup.hidden = false;
  convertActionRow.hidden = false;
}

targetSeg.addEventListener("click", e => {
  const btn = e.target.closest(".seg-btn");
  if (!btn) return;
  targetSeg.querySelectorAll(".seg-btn").forEach(b => b.classList.remove("active"));
  btn.classList.add("active");
  convertTarget = btn.dataset.target;
});

convertGoBtn.addEventListener("click", async () => {
  if (!convertFile || !convertTarget) return;
  showError(convertErrorEl, null);
  setBusy(convertGoBtn, true);

  const formData = new FormData();
  formData.append("file", convertFile);
  formData.append("target", convertTarget);

  try {
    const resp = await fetch("/api/convert", { method: "POST", body: formData });
    if (!resp.ok) {
      const err = await resp.json().catch(() => ({}));
      throw new Error(err.error || "Conversion failed.");
    }
    const blob = await resp.blob();
    const baseName = convertFile.name.replace(/\.[^/.]+$/, "");
    const extMap = { image: "jpg", word: "docx", excel: "xlsx", pdf: "pdf" };
    triggerDownload(blob, `${baseName}.${extMap[convertTarget]}`);
    showToast("Converted — download started.");
  } catch (err) {
    showError(convertErrorEl, err.message || "Conversion failed. Please try again.");
  } finally {
    setBusy(convertGoBtn, false);
  }
});
