"use strict";

(() => {
  const STORAGE = {
    theme: "vps-panel-theme",
    background: "vps-panel-background",
    overlay: "vps-panel-background-overlay",
    blur: "vps-panel-background-blur"
  };
  const DEFAULTS = { theme: "dark", background: "", overlay: 58, blur: 8 };
  const THEMES = new Set(["dark", "light", "glass"]);
  const MAX_DATA_URL_LENGTH = 2800000;
  const root = document.documentElement;
  const body = document.body;
  const photo = document.querySelector(".background-photo");
  const metaTheme = document.querySelector('meta[name="theme-color"]');
  const toggle = document.getElementById("theme-settings-toggle");
  const panel = document.getElementById("theme-settings-panel");
  const closeButton = document.getElementById("theme-settings-close");
  const uploadButton = document.getElementById("background-upload-button");
  const uploadInput = document.getElementById("background-upload");
  const clearButton = document.getElementById("background-clear-button");
  const resetButton = document.getElementById("theme-reset-button");
  const overlayInput = document.getElementById("background-overlay");
  const blurInput = document.getElementById("background-blur");
  const overlayValue = document.getElementById("background-overlay-value");
  const blurValue = document.getElementById("background-blur-value");
  const status = document.getElementById("theme-status");
  const choices = [...document.querySelectorAll("[data-theme-choice]")];

  function read(key, fallback) {
    try {
      const value = localStorage.getItem(key);
      return value == null ? fallback : value;
    } catch (_) {
      return fallback;
    }
  }

  function readNumber(key, fallback, min, max) {
    const value = Number(read(key, fallback));
    return Number.isFinite(value) ? Math.max(min, Math.min(max, value)) : fallback;
  }

  const state = {
    theme: THEMES.has(read(STORAGE.theme, DEFAULTS.theme)) ? read(STORAGE.theme, DEFAULTS.theme) : DEFAULTS.theme,
    background: read(STORAGE.background, DEFAULTS.background),
    overlay: readNumber(STORAGE.overlay, DEFAULTS.overlay, 0, 90),
    blur: readNumber(STORAGE.blur, DEFAULTS.blur, 0, 24)
  };

  function save(key, value) {
    try {
      localStorage.setItem(key, String(value));
      return true;
    } catch (_) {
      return false;
    }
  }

  function remove(key) {
    try { localStorage.removeItem(key); } catch (_) {}
  }

  function setStatus(message) {
    if (status) status.textContent = message;
  }

  function applyState() {
    root.dataset.theme = state.theme;
    root.style.setProperty("--background-overlay-opacity", String(state.overlay / 100));
    root.style.setProperty("--background-blur", `${state.blur}px`);
    body.classList.toggle("has-background", Boolean(state.background));
    if (photo) photo.style.backgroundImage = state.background ? `url("${state.background}")` : "none";
    if (metaTheme) metaTheme.content = state.theme === "light" ? "#eef2f7" : "#0b1020";
    choices.forEach((choice) => {
      const active = choice.dataset.themeChoice === state.theme;
      choice.classList.toggle("is-active", active);
      choice.setAttribute("aria-pressed", String(active));
    });
    if (overlayInput) overlayInput.value = String(state.overlay);
    if (blurInput) blurInput.value = String(state.blur);
    if (overlayValue) overlayValue.value = `${state.overlay}%`;
    if (blurValue) blurValue.value = `${state.blur} px`;
    if (clearButton) clearButton.disabled = !state.background;
  }

  function setTheme(theme) {
    if (!THEMES.has(theme)) return;
    state.theme = theme;
    save(STORAGE.theme, theme);
    applyState();
  }

  function setRangeState(key, value) {
    state[key] = value;
    save(STORAGE[key], value);
    applyState();
  }

  function setPanelOpen(open) {
    if (!toggle || !panel) return;
    panel.hidden = !open;
    toggle.setAttribute("aria-expanded", String(open));
    if (open) {
      const active = panel.querySelector(".theme-choice.is-active");
      (active || closeButton)?.focus();
    }
  }

  function loadImage(file) {
    return new Promise((resolve, reject) => {
      const url = URL.createObjectURL(file);
      const image = new Image();
      image.onload = () => {
        URL.revokeObjectURL(url);
        resolve(image);
      };
      image.onerror = () => {
        URL.revokeObjectURL(url);
        reject(new Error("无法读取这张图片，请选择 JPG、PNG 或 WebP 文件。"));
      };
      image.src = url;
    });
  }

  async function compressImage(file) {
    const image = await loadImage(file);
    const dimensions = [1920, 1600, 1280, 1024, 800];
    let best = "";
    for (const maxDimension of dimensions) {
      const scale = Math.min(1, maxDimension / Math.max(image.naturalWidth, image.naturalHeight));
      const canvas = document.createElement("canvas");
      canvas.width = Math.max(1, Math.round(image.naturalWidth * scale));
      canvas.height = Math.max(1, Math.round(image.naturalHeight * scale));
      const context = canvas.getContext("2d", { alpha: false });
      context.fillStyle = "#0b1020";
      context.fillRect(0, 0, canvas.width, canvas.height);
      context.imageSmoothingEnabled = true;
      context.imageSmoothingQuality = "high";
      context.drawImage(image, 0, 0, canvas.width, canvas.height);
      for (const quality of [0.82, 0.72, 0.62]) {
        const dataUrl = canvas.toDataURL("image/jpeg", quality);
        if (!best || dataUrl.length < best.length) best = dataUrl;
        if (dataUrl.length <= MAX_DATA_URL_LENGTH) return dataUrl;
      }
    }
    if (best.length <= MAX_DATA_URL_LENGTH) return best;
    throw new Error("图片压缩后仍然过大，请选择尺寸较小的照片。");
  }

  choices.forEach((choice) => {
    choice.addEventListener("click", () => setTheme(choice.dataset.themeChoice));
  });

  toggle?.addEventListener("click", () => setPanelOpen(panel.hidden));
  closeButton?.addEventListener("click", () => setPanelOpen(false));
  document.addEventListener("click", (event) => {
    if (panel && !panel.hidden && toggle && !toggle.contains(event.target) && !panel.contains(event.target)) {
      setPanelOpen(false);
    }
  });
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && panel && !panel.hidden) {
      setPanelOpen(false);
      toggle.focus();
    }
  });

  overlayInput?.addEventListener("input", () => setRangeState("overlay", Number(overlayInput.value)));
  blurInput?.addEventListener("input", () => setRangeState("blur", Number(blurInput.value)));

  uploadButton?.addEventListener("click", () => uploadInput.click());
  uploadInput?.addEventListener("change", async () => {
    const [file] = uploadInput.files;
    uploadInput.value = "";
    if (!file) return;
    if (!file.type.startsWith("image/")) {
      setStatus("请选择 JPG、PNG 或 WebP 图片。");
      return;
    }
    uploadButton.disabled = true;
    uploadButton.textContent = "正在压缩…";
    setStatus("正在压缩并保存到当前浏览器…");
    try {
      const dataUrl = await compressImage(file);
      if (!save(STORAGE.background, dataUrl)) {
        throw new Error("浏览器本地存储空间不足，无法保存这张背景。");
      }
      state.background = dataUrl;
      applyState();
      setStatus(`背景已保存（约 ${Math.max(0.1, dataUrl.length / 1048576).toFixed(1)} MB）。`);
    } catch (error) {
      setStatus(error.message);
    } finally {
      uploadButton.disabled = false;
      uploadButton.textContent = "上传本地照片";
    }
  });

  clearButton?.addEventListener("click", () => {
    state.background = "";
    remove(STORAGE.background);
    applyState();
    setStatus("背景已清除，其他外观设置保持不变。");
  });

  resetButton?.addEventListener("click", () => {
    Object.assign(state, DEFAULTS);
    Object.values(STORAGE).forEach(remove);
    applyState();
    setStatus("已恢复深色默认主题和页面背景。");
  });

  applyState();
  if (status && state.background) setStatus("已载入保存在当前浏览器中的背景照片。");
})();
