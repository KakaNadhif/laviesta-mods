let catalogData = {
  packName: 'La Viesta Modpack',
  serverIp: 'play.laviesta.my.id',
  loader: 'Fabric',
  categories: [],
  versions: [],
  modsByVersion: {},
};
let activeVersion = '';
let selectedFiles = new Set();
let collapsedCategories = new Set();
let searchQuery = '';
let isDownloading = false;

function showToast(message) {
  const toast = document.getElementById('toast');
  const msg = document.getElementById('toast-msg');
  msg.textContent = message;
  toast.classList.remove('hidden');
  toast.classList.add('flex');
  clearTimeout(window._toastTimer);
  window._toastTimer = setTimeout(() => {
    toast.classList.add('hidden');
    toast.classList.remove('flex');
  }, 2800);
}

function copyServerIp() {
  const ip = catalogData.serverIp || 'play.laviesta.my.id';
  if (navigator.clipboard) {
    navigator.clipboard.writeText(ip).catch(() => {});
  }
  showToast(`IP Server "${ip}" berhasil disalin!`);
}

function getActiveMods() {
  return catalogData.modsByVersion[activeVersion] || [];
}

async function initCatalog() {
  const res = await fetch('./catalog.json', { cache: 'no-cache' });
  catalogData = await res.json();

  document.getElementById('pack-title').textContent = (catalogData.packName || 'La Viesta Modpack').toUpperCase();
  document.getElementById('server-ip-label').textContent = catalogData.serverIp || 'play.laviesta.my.id';

  const params = new URLSearchParams(window.location.search);
  const requestedVer = params.get('version');
  const versions = catalogData.versions || [];
  activeVersion = requestedVer && versions.includes(requestedVer) ? requestedVer : versions[0] || '1.21.11';

  const verSelect = document.getElementById('version-select');
  if (verSelect) {
    verSelect.innerHTML = versions
      .map((v) => `<option value="${v}" ${v === activeVersion ? 'selected' : ''}>${catalogData.loader} ${v}</option>`)
      .join('');
  }

  applyInitialSelection(params.get('mods'));
  renderAll();
}

function applyInitialSelection(sharedModsParam) {
  selectedFiles.clear();
  const mods = getActiveMods();
  if (sharedModsParam) {
    sharedModsParam.split(',').forEach((f) => selectedFiles.add(f.trim()));
  } else {
    mods.forEach((m) => selectedFiles.add(m.filename));
  }
  mods.forEach((m) => {
    if (m.required) selectedFiles.add(m.filename);
  });
}

function switchVersion(ver) {
  activeVersion = ver;
  applyInitialSelection(null);
  renderAll();
  showToast(`Menampilkan mod untuk Minecraft ${ver}`);
}

function renderAll() {
  renderCategories();
  renderSelectedSidebar();
}

function toggleCategory(catId) {
  if (collapsedCategories.has(catId)) {
    collapsedCategories.delete(catId);
  } else {
    collapsedCategories.add(catId);
  }
  renderCategories();
}

function toggleMod(filename) {
  const mod = getActiveMods().find((m) => m.filename === filename);
  if (!mod) return;
  if (mod.required) {
    showToast(`${mod.name} adalah mod wajib untuk server.`);
    return;
  }

  if (selectedFiles.has(filename)) {
    selectedFiles.delete(filename);
  } else {
    selectedFiles.add(filename);
  }
  renderAll();
}

function renderCategories() {
  const container = document.getElementById('categories-container');
  const q = searchQuery.trim().toLowerCase();
  const mods = getActiveMods();

  const html = catalogData.categories
    .map((cat) => {
      const catMods = mods.filter((m) => {
        if (m.category !== cat.id) return false;
        if (!q) return true;
        return (
          m.name.toLowerCase().includes(q) ||
          m.description.toLowerCase().includes(q) ||
          m.filename.toLowerCase().includes(q)
        );
      });

      if (catMods.length === 0) return '';

      const isCollapsed = collapsedCategories.has(cat.id) && !q;
      const selectedCount = catMods.filter((m) => selectedFiles.has(m.filename)).length;

      return `
        <section class="bg-vt-panel border border-vt-border rounded-lg overflow-hidden">
          <button onclick="toggleCategory('${cat.id}')" class="w-full px-4 py-3 flex items-center justify-between bg-vt-card/60 hover:bg-vt-card transition-colors text-left">
            <div class="flex items-center gap-2.5">
              <span class="w-3 h-3 rounded-sm shrink-0" style="background-color: ${cat.color}"></span>
              <h2 class="font-semibold text-sm sm:text-base text-white">${cat.name}</h2>
              <span class="text-xs text-slate-400">(${selectedCount}/${catMods.length} dipilih)</span>
            </div>
            <span class="text-slate-400 text-xs">${isCollapsed ? '▼ Buka' : '▲ Tutup'}</span>
          </button>

          ${
            isCollapsed
              ? ''
              : `
            <div class="p-4 grid sm:grid-cols-2 xl:grid-cols-3 gap-3">
              ${catMods.map((mod) => renderModCard(mod)).join('')}
            </div>
          `
          }
        </section>
      `;
    })
    .join('');

  container.innerHTML =
    html ||
    `<div class="bg-vt-panel border border-vt-border rounded-lg p-8 text-center text-slate-400">
      Tidak ada mod yang cocok dengan pencarian "<span class="text-white">${searchQuery}</span>".
    </div>`;
}

function renderModCard(mod) {
  const isSelected = selectedFiles.has(mod.filename);
  const cardClass = mod.required
    ? 'required-card cursor-not-allowed'
    : isSelected
    ? 'selected cursor-pointer'
    : 'border-vt-border bg-vt-card hover:bg-vt-cardHover cursor-pointer';

  const badge = mod.required
    ? `<span class="px-1.5 py-0.5 text-[10px] font-bold uppercase rounded bg-emerald-500/20 text-emerald-300 border border-emerald-500/40">Wajib</span>`
    : isSelected
    ? `<span class="px-1.5 py-0.5 text-[10px] font-bold uppercase rounded bg-vt-accent text-slate-950">✓ Dipilih</span>`
    : `<span class="px-1.5 py-0.5 text-[10px] font-medium uppercase rounded bg-vt-bg text-slate-400 border border-vt-border">Opsional</span>`;

  return `
    <div onclick="toggleMod('${mod.filename}')" class="mod-card border-2 rounded-lg p-3.5 flex flex-col justify-between gap-2.5 ${cardClass}">
      <div>
        <div class="flex items-start justify-between gap-2 mb-1.5">
          <h3 class="font-semibold text-sm text-white leading-snug">${mod.name}</h3>
          ${badge}
        </div>
        <p class="text-xs text-slate-400 leading-relaxed line-clamp-3">${mod.description}</p>
      </div>
      <div class="flex items-center justify-between text-[11px] text-slate-500 pt-2 border-t border-vt-border/50">
        <span class="truncate max-w-[140px]" title="${mod.version}">v${mod.version}</span>
        <span>${formatSize(mod.sizeKB)}</span>
      </div>
    </div>
  `;
}

function formatSize(kb) {
  const num = Number(kb);
  if (num >= 1024) return `${(num / 1024).toFixed(1)} MB`;
  return `${num.toFixed(1)} KB`;
}

function renderSelectedSidebar() {
  const listEl = document.getElementById('selected-list');
  const summaryEl = document.getElementById('selected-summary');

  const chosenMods = getActiveMods().filter((m) => selectedFiles.has(m.filename));
  const totalKB = chosenMods.reduce((acc, m) => acc + m.sizeKB, 0);

  summaryEl.textContent = `${chosenMods.length} mod terpilih • ${formatSize(totalKB)}`;

  if (chosenMods.length === 0) {
    listEl.innerHTML = `<div class="text-xs text-slate-500 text-center py-6">Belum ada mod yang dipilih.</div>`;
    return;
  }

  listEl.innerHTML = chosenMods
    .map(
      (mod) => `
      <div class="flex items-center justify-between gap-2 py-1.5 px-1">
        <div class="min-w-0">
          <div class="text-xs font-medium text-slate-200 truncate">${mod.name}</div>
          <div class="text-[11px] text-slate-500 truncate">${mod.required ? 'Wajib' : 'Opsional'} &bull; ${formatSize(mod.sizeKB)}</div>
        </div>
        ${
          mod.required
            ? `<span class="text-[10px] text-emerald-400 font-semibold px-1.5">LOCK</span>`
            : `<button onclick="toggleMod('${mod.filename}')" class="text-slate-400 hover:text-red-400 px-1.5 text-sm" title="Hapus dari pilihan">&times;</button>`
        }
      </div>
    `
    )
    .join('');
}

function applyPreset(preset) {
  selectedFiles.clear();
  getActiveMods().forEach((m) => {
    if (m.required) {
      selectedFiles.add(m.filename);
      return;
    }
    if (preset === 'all') {
      selectedFiles.add(m.filename);
    } else if (preset === 'fps' && m.category === 'performance') {
      selectedFiles.add(m.filename);
    } else if (preset === 'visual' && (m.category === 'performance' || m.category === 'visual')) {
      selectedFiles.add(m.filename);
    }
  });
  renderAll();
  showToast('Preset diterapkan!');
}

function copyShareLink() {
  const files = Array.from(selectedFiles).join(',');
  const baseUrl = window.location.origin + window.location.pathname;
  const url = `${baseUrl}?version=${encodeURIComponent(activeVersion)}&mods=${encodeURIComponent(files)}`;
  if (navigator.clipboard) {
    navigator.clipboard.writeText(url).catch(() => {});
  }
  showToast('Link pilihan mod berhasil disalin!');
}

async function downloadZip() {
  if (isDownloading) return;
  const chosenMods = getActiveMods().filter((m) => selectedFiles.has(m.filename));
  if (chosenMods.length === 0) {
    showToast('Pilih minimal 1 mod terlebih dahulu.');
    return;
  }

  if (typeof JSZip === 'undefined') {
    showToast('Gagal memuat JSZip. Coba refresh halaman.');
    return;
  }

  isDownloading = true;
  const btn = document.getElementById('download-btn');
  const btnText = document.getElementById('download-btn-text');
  btn.disabled = true;

  try {
    const zip = new JSZip();
    const modsFolder = zip.folder('mods');
    let completed = 0;
    const total = chosenMods.length;
    const queue = [...chosenMods];

    const worker = async () => {
      while (queue.length > 0) {
        const mod = queue.shift();
        const fileUrl = `./${mod.path.split('/').map(encodeURIComponent).join('/')}`;
        const resp = await fetch(fileUrl);
        if (!resp.ok) throw new Error(`Gagal mengunduh ${mod.filename}`);
        const buf = await resp.arrayBuffer();
        modsFolder.file(mod.filename, buf);
        completed++;
        btnText.textContent = `MENGUNDUH ${completed}/${total}...`;
      }
    };

    const concurrency = Math.min(6, total);
    await Promise.all(Array.from({ length: concurrency }, () => worker()));

    btnText.textContent = 'MEMBUAT FILE .ZIP...';
    const readme = [
      `${catalogData.packName} (${catalogData.loader} ${activeVersion})`,
      `Server IP: ${catalogData.serverIp || 'play.laviesta.my.id'}`,
      '========================================',
      'Cara Pasang:',
      `1. Pastikan sudah install Fabric Loader ${activeVersion}.`,
      "2. Ekstrak folder 'mods' dari ZIP ini ke dalam folder '.minecraft' kamu.",
      '3. Jalankan Minecraft dan masuk ke: ' + (catalogData.serverIp || 'play.laviesta.my.id'),
      '',
      `Daftar Mod (${chosenMods.length}):`,
      ...chosenMods.map((m) => `- ${m.name} (${m.version}) [${m.filename}]`),
    ].join('\n');
    zip.file('README.txt', readme);

    const blob = await zip.generateAsync({ type: 'blob' });
    const slug = (catalogData.packName || 'modpack').toLowerCase().replace(/[^a-z0-9_-]+/g, '-');
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = `${slug}-${activeVersion}.zip`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 5000);

    showToast(`Berhasil mengunduh ${chosenMods.length} mod dalam .zip!`);
  } catch (err) {
    console.error(err);
    showToast(err.message || 'Terjadi kesalahan saat membuat .zip.');
  } finally {
    isDownloading = false;
    btn.disabled = false;
    btnText.textContent = 'DOWNLOAD MODPACK (.ZIP)';
  }
}

['search-input', 'search-input-mobile'].forEach((id) => {
  document.getElementById(id)?.addEventListener('input', (e) => {
    searchQuery = e.target.value;
    renderCategories();
  });
});

document.addEventListener('DOMContentLoaded', initCatalog);
