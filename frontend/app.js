const el = (id) => document.getElementById(id);

let selectedPath = null;

async function fetchJson(url) {
  const r = await fetch(url);
  if (!r.ok) {
    const t = await r.text();
    throw new Error(t || r.statusText);
  }
  return r.json();
}

function setStatus(msg) {
  el("status").textContent = msg || "";
}

async function loadHealth() {
  try {
    const data = await fetchJson("/api/health");
    el("log-root").textContent = `LOG_ROOT: ${data.logRoot}`;
  } catch (e) {
    el("log-root").textContent = "无法连接后端 /api/health";
  }
}

function renderFileList(files) {
  const ul = el("file-list");
  ul.innerHTML = "";
  for (const f of files) {
    const li = document.createElement("li");
    li.textContent = f.path;
    li.dataset.path = f.path;
    if (f.path === selectedPath) li.classList.add("selected");
    li.addEventListener("click", () => {
      selectFile(f.path);
    });
    ul.appendChild(li);
  }
}

function selectFile(path) {
  selectedPath = path;
  const ul = el("file-list");
  [...ul.children].forEach((c) => {
    c.classList.toggle("selected", c.dataset.path === path);
  });
  setStatus(`已选择: ${selectedPath}`);
  loadTail();
}

async function refreshList() {
  setStatus("加载文件列表…");
  try {
    const data = await fetchJson("/api/logs");
    const files = data.files || [];
    const paths = new Set(files.map((f) => f.path));
    if (!files.length) {
      selectedPath = null;
      el("log-view").innerHTML = "";
      el("log-summary").innerHTML = "";
      renderFileList([]);
      setStatus("logs 目录下没有文件");
      return;
    }
    if (!selectedPath || !paths.has(selectedPath)) {
      selectedPath = files[0].path;
    }
    renderFileList(files);
    selectFile(selectedPath);
  } catch (e) {
    setStatus(`列表失败: ${e.message}`);
  }
}

function renderLogPayload(data, meta) {
  const root = el("log-view");
  const sumEl = el("log-summary");
  root.innerHTML = "";
  sumEl.innerHTML = "";

  const rows = data.lines || [];
  const isPlain = rows.length > 0 && typeof rows[0] === "string";

  if (isPlain) {
    const text = rows.join("\n");
    root.textContent = text;
  } else {
    const summary = data.summary || [];
    if (summary.length) {
      const frag = document.createDocumentFragment();
      for (const s of summary) {
        const chip = document.createElement("span");
        chip.className = `log-chip cat-${safeCssClass(s.category)}`;
        chip.textContent = `${s.label} ${s.count}`;
        frag.appendChild(chip);
      }
      sumEl.appendChild(frag);
    }

    const frag = document.createDocumentFragment();
    for (const row of rows) {
      const line = row.text ?? row;
      const category = row.category ?? "unknown";
      const label = row.label ?? "";
      const div = document.createElement("div");
      div.className = `log-line cat-${safeCssClass(category)}`;
      const span = document.createElement("span");
      span.className = "log-line-label";
      span.textContent = label;
      const textSpan = document.createElement("span");
      textSpan.className = "log-line-text";
      textSpan.textContent = line;
      div.appendChild(span);
      div.appendChild(textSpan);
      frag.appendChild(div);
    }
    root.appendChild(frag);
  }

  const parts = [];
  if (meta.path) parts.push(meta.path);
  if (meta.totalLines != null) parts.push(`总行数 ${meta.totalLines}`);
  if (meta.offset != null) parts.push(`offset ${meta.offset}`);
  if (meta.limit != null) parts.push(`limit ${meta.limit}`);
  if (meta.truncated) parts.push("（缓冲区截断，行数过多）");
  setStatus(parts.join(" · "));
}

function safeCssClass(s) {
  return String(s).replace(/[^a-zA-Z0-9_-]/g, "");
}

async function loadTail() {
  if (!selectedPath) {
    setStatus("请先选择一个文件");
    return;
  }
  const n = Number(el("tail-lines").value) || 200;
  setStatus("读取末尾…");
  try {
    const data = await fetchJson(
      `/api/logs/tail?path=${encodeURIComponent(selectedPath)}&lines=${n}`
    );
    renderLogPayload(data, { path: data.path, truncated: data.truncated });
  } catch (e) {
    setStatus(`读取失败: ${e.message}`);
  }
}

async function loadPage() {
  if (!selectedPath) {
    setStatus("请先选择一个文件");
    return;
  }
  const offset = Number(el("page-offset").value) || 0;
  const limit = Number(el("page-limit").value) || 500;
  setStatus("分页读取…");
  try {
    const data = await fetchJson(
      `/api/logs/content?path=${encodeURIComponent(selectedPath)}&offset=${offset}&limit=${limit}`
    );
    renderLogPayload(data, {
      path: data.path,
      totalLines: data.totalLines,
      offset: data.offset,
      limit: data.limit,
    });
  } catch (e) {
    setStatus(`读取失败: ${e.message}`);
  }
}

el("btn-refresh-list").addEventListener("click", refreshList);
el("btn-tail").addEventListener("click", loadTail);
el("btn-page").addEventListener("click", loadPage);

loadHealth();
refreshList();
