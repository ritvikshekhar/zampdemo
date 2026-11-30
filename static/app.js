/**
 * Business Buddy — Interactive Invoice Review App
 */

const SCENARIOS = [
  {
    filename: '01_happy_path_clean.pdf',
    title: 'Clean 3-Way Match',
    vendor: 'CloudScale Solutions LLC',
    po: 'PO-2026-101',
    amount: '$4,500.00',
    badge: 'Ready to Pay',
    badgeClass: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    desc: 'Line items, quantities, and rates match PO perfectly under Net 30.'
  },
  {
    filename: '02_split_po_partial.pdf',
    title: 'Partial PO Delivery',
    vendor: 'Apex Hardware',
    po: 'PO-2026-102',
    amount: '$5,000.00',
    badge: 'Partial Approval',
    badgeClass: 'bg-blue-50 text-blue-700 border-blue-200',
    desc: 'Partial delivery of 1 server against $12k PO. Deducts balance cleanly.'
  },
  {
    filename: '03_tolerance_warning.pdf',
    title: 'Minor Fee Tolerance',
    vendor: 'OmniOffice Logistics',
    po: 'PO-2026-103',
    amount: '$1,262.50',
    badge: 'Approved with Fee',
    badgeClass: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    desc: 'Includes +$12.50 (+1.0%) fuel fee, within company ±2% / $25 policy.'
  },
  {
    filename: '04_tolerance_exceeded_flag.pdf',
    title: 'Unit Price Hike',
    vendor: 'OmniOffice Logistics',
    po: 'PO-2026-103',
    amount: '$1,475.00',
    badge: 'Needs Review',
    badgeClass: 'bg-amber-50 text-amber-700 border-amber-200',
    desc: 'Billed $295/unit vs contracted $250 (+18%). Exceeds tolerance ceiling.'
  },
  {
    filename: '05_duplicate_fraud_reject.pdf',
    title: 'Duplicate Guardrail',
    vendor: 'CyberShield Security',
    po: 'PO-2026-104',
    amount: '$8,000.00',
    badge: 'Rejected',
    badgeClass: 'bg-rose-50 text-rose-700 border-rose-200',
    desc: 'Duplicate bill #INV-CS-9901 already settled on 2026-11-10.'
  },
  {
    filename: '06_vendor_alias_implied_po.pdf',
    title: 'Vendor Alias Match',
    vendor: 'Apex Tech Solutions',
    po: 'Implied PO-2026-102',
    amount: '$2,000.00',
    badge: 'Ready to Pay',
    badgeClass: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    desc: 'DBA trade alias resolved to registered entity with implied open PO.'
  }
];

let currentFilename = null;
let currentReviewResult = null;
let stageInterval = null;
let itemsExpanded = true;
let policiesExpanded = false;

document.addEventListener('DOMContentLoaded', () => {
  lucide.createIcons();
  initTabs();
  initUpload();
  initDragDrop();
  initPOModal();
  initCollapsibles();
  initKeyboardShortcuts();
  renderScenarioCards();
  loadPOs();
  loadHistory();
  showEmptyState();
});

// ===== Toast Notifications =====
function showToast(message, type = 'info', duration = 3000) {
  const container = document.getElementById('toast-container');
  if (!container) return;

  const toast = document.createElement('div');
  toast.className = `toast ${type}`;

  const iconName = type === 'success' ? 'check-circle' : type === 'warning' ? 'alert-triangle' : type === 'error' ? 'x-circle' : 'info';
  const color = type === 'success' ? '#059669' : type === 'warning' ? '#d97706' : type === 'error' ? '#dc2626' : '#2563eb';

  toast.innerHTML = `
    <i data-lucide="${iconName}" class="w-4 h-4 flex-shrink-0" style="color: ${color}"></i>
    <span>${message}</span>
  `;
  container.appendChild(toast);
  lucide.createIcons({ nodes: [toast] });

  setTimeout(() => {
    toast.classList.add('toast-dismiss');
    setTimeout(() => toast.remove(), 300);
  }, duration);
}

// ===== Scenario Cards on Empty State =====
function renderScenarioCards() {
  const container = document.getElementById('scenario-cards-grid');
  if (!container) return;

  container.innerHTML = SCENARIOS.map((s, idx) => `
    <div onclick="selectSample('${s.filename}')" class="scenario-card space-y-3.5 group">
      <div class="flex items-start justify-between gap-2">
        <span class="text-xs font-semibold px-2.5 py-0.5 rounded-full border ${s.badgeClass}">${s.badge}</span>
        <span class="text-sm font-bold text-slate-900 font-mono tabular-nums">${s.amount}</span>
      </div>
      <div class="space-y-1">
        <h4 class="text-sm font-bold text-slate-900 group-hover:text-blue-600 transition-colors">${s.title}</h4>
        <p class="text-xs text-slate-400 font-medium">${s.vendor} · <span class="font-mono text-blue-600">${s.po}</span></p>
      </div>
      <p class="text-xs text-slate-500 leading-relaxed">${s.desc}</p>
      <div class="pt-2.5 border-t border-slate-100 flex items-center justify-between text-xs text-slate-400 group-hover:text-blue-600 transition-colors font-medium">
        <span>Click to test invoice</span>
        <i data-lucide="arrow-right" class="w-3.5 h-3.5 group-hover:translate-x-0.5 transition-transform"></i>
      </div>
    </div>
  `).join('');

  lucide.createIcons({ nodes: [container] });
}

// ===== View State Management =====
function showEmptyState() {
  if (stageInterval) clearInterval(stageInterval);
  document.getElementById('empty-state').classList.remove('hidden');
  document.getElementById('completion-state').classList.add('hidden');
  document.getElementById('processing-state').classList.add('hidden');
  document.getElementById('review-grid').classList.add('hidden');
  document.getElementById('invoice-iframe').src = 'about:blank';
  currentFilename = null;
  currentReviewResult = null;
}

function showProcessing() {
  document.getElementById('empty-state').classList.add('hidden');
  document.getElementById('completion-state').classList.add('hidden');
  document.getElementById('review-grid').classList.add('hidden');
  document.getElementById('processing-state').classList.remove('hidden');
  resetStages();
  animateStages();
}

function showReview() {
  if (stageInterval) clearInterval(stageInterval);
  document.getElementById('empty-state').classList.add('hidden');
  document.getElementById('completion-state').classList.add('hidden');
  document.getElementById('processing-state').classList.add('hidden');
  const grid = document.getElementById('review-grid');
  grid.classList.remove('hidden');
  grid.classList.remove('animate-slide-up');
  void grid.offsetWidth;
  grid.classList.add('animate-slide-up');
}

function showCompletion(type, title, desc) {
  if (stageInterval) clearInterval(stageInterval);
  document.getElementById('empty-state').classList.add('hidden');
  document.getElementById('processing-state').classList.add('hidden');
  document.getElementById('review-grid').classList.add('hidden');
  document.getElementById('invoice-iframe').src = 'about:blank';

  const wrapper = document.getElementById('completion-icon-wrapper');
  const icon = document.getElementById('completion-icon');
  const titleEl = document.getElementById('completion-title');
  const descEl = document.getElementById('completion-desc');

  if (type === 'approved') {
    wrapper.className = 'w-16 h-16 rounded-2xl bg-emerald-50 text-emerald-600 flex items-center justify-center mx-auto animate-bounce-in';
    icon.setAttribute('data-lucide', 'check');
  } else {
    wrapper.className = 'w-16 h-16 rounded-2xl bg-amber-50 text-amber-600 flex items-center justify-center mx-auto animate-bounce-in';
    icon.setAttribute('data-lucide', 'pause');
  }

  titleEl.innerText = title;
  descEl.innerText = desc;
  document.getElementById('completion-state').classList.remove('hidden');
  lucide.createIcons();
}

// Advance to next sample in order
function reviewNextSample() {
  const filenames = SCENARIOS.map(s => s.filename);
  let nextIdx = 0;
  if (currentFilename) {
    const currIdx = filenames.indexOf(currentFilename);
    if (currIdx !== -1 && currIdx < filenames.length - 1) {
      nextIdx = currIdx + 1;
    }
  }
  selectSample(filenames[nextIdx]);
}

// ===== Processing Stages Animation =====
function resetStages() {
  if (stageInterval) clearInterval(stageInterval);
  document.querySelectorAll('.stage-step').forEach(step => {
    step.classList.remove('active', 'done');
  });
}

function animateStages() {
  const steps = document.querySelectorAll('.stage-step');
  let i = 0;
  stageInterval = setInterval(() => {
    if (i > 0 && i <= steps.length) steps[i - 1].classList.remove('active');
    if (i > 0 && i <= steps.length) steps[i - 1].classList.add('done');
    if (i < steps.length) {
      steps[i].classList.add('active');
      i++;
    } else {
      clearInterval(stageInterval);
    }
  }, 320);
}

// ===== Tab Navigation =====
function initTabs() {
  const tabs = document.querySelectorAll('.nav-tab');
  tabs.forEach(tab => {
    tab.addEventListener('click', () => {
      tabs.forEach(t => {
        t.classList.remove('active');
        t.style.background = '';
        t.style.color = '';
        t.style.boxShadow = '';
      });
      tab.classList.add('active');

      const target = tab.dataset.target;
      document.querySelectorAll('.tab-content').forEach(c => c.classList.add('hidden'));
      const el = document.getElementById(target);
      if (el) el.classList.remove('hidden');

      if (target === 'tab-pos') loadPOs();
      else if (target === 'tab-history') loadHistory();
    });
  });

  document.getElementById('btn-clear-history')?.addEventListener('click', async () => {
    await fetch('/api/history/clear', { method: 'POST' });
    loadHistory();
    showToast('Review history cleared', 'info');
  });
}

// Reset Demo State
async function resetDemoState() {
  try {
    const res = await fetch('/api/reset-demo', { method: 'POST' });
    if (res.ok) {
      showToast('ERP balances & history reset to pristine demo state', 'success');
      loadPOs();
      loadHistory();
      showEmptyState();
    }
  } catch (err) {
    showToast('Failed to reset demo: ' + err.message, 'error');
  }
}

// ===== Sample Selection =====
async function selectSample(filename) {
  currentFilename = filename;
  showProcessing();

  const pdfUrl = `/api/samples/${filename}`;
  document.getElementById('preview-filename').innerText = filename;
  document.getElementById('preview-open-link').href = pdfUrl;

  await executeReview({ filename }, pdfUrl);
}

// ===== File Upload =====
function initUpload() {
  const topInput = document.getElementById('custom-file-input');
  const heroInput = document.getElementById('hero-file-input');

  const onFileChange = async (e) => {
    const file = e.target.files[0];
    if (file) await handleFileUpload(file);
    e.target.value = '';
  };

  topInput?.addEventListener('change', onFileChange);
  heroInput?.addEventListener('change', onFileChange);
}

async function handleFileUpload(file) {
  const isPdf = file.type === 'application/pdf' || file.name.toLowerCase().endsWith('.pdf');
  const isImage = file.type.startsWith('image/') || file.name.match(/\.(png|jpe?g)$/i);
  if (!isPdf && !isImage) {
    showToast('Please upload a PDF document or invoice photo (JPG/PNG)', 'warning');
    return;
  }

  currentFilename = file.name;
  document.querySelectorAll('.pill-btn').forEach(b => b.classList.remove('active'));
  document.getElementById('preview-filename').innerText = file.name;
  showProcessing();

  const blobUrl = URL.createObjectURL(file);
  document.getElementById('preview-open-link').href = blobUrl;

  await executeReview({ file }, blobUrl);
}

// ===== Drag & Drop =====
function initDragDrop() {
  const overlay = document.getElementById('drop-overlay');
  let dragCounter = 0;

  window.addEventListener('dragenter', (e) => {
    e.preventDefault();
    dragCounter++;
    if (dragCounter === 1 && overlay) overlay.classList.remove('hidden');
  });

  window.addEventListener('dragleave', (e) => {
    e.preventDefault();
    dragCounter--;
    if (dragCounter <= 0 && overlay) {
      dragCounter = 0;
      overlay.classList.add('hidden');
    }
  });

  window.addEventListener('dragover', (e) => e.preventDefault());

  window.addEventListener('drop', async (e) => {
    e.preventDefault();
    dragCounter = 0;
    if (overlay) overlay.classList.add('hidden');

    const file = e.dataTransfer.files[0];
    if (file) await handleFileUpload(file);
  });
}

// ===== Execute Review API Call =====
async function executeReview({ filename, file }, pdfViewerUrl) {
  const formData = new FormData();
  if (file) formData.append('file', file);
  else if (filename) formData.append('filename', filename);

  try {
    const res = await fetch('/api/process', { method: 'POST', body: formData });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const result = await res.json();
    currentReviewResult = result;

    // Small delay so the 5 stage progress animation completes visually
    await new Promise(r => setTimeout(r, 1600));

    // Update PDF viewer
    const iframe = document.getElementById('invoice-iframe');
    if (iframe) iframe.src = pdfViewerUrl;

    renderReview(result);
    showReview();
    loadHistory();
  } catch (err) {
    showToast('Failed to review invoice: ' + err.message, 'error');
    showEmptyState();
  }
}

// ===== Render Review =====
function renderReview(result) {
  const d = result.decision;
  const badge = document.getElementById('verdict-badge');
  const bar = document.getElementById('verdict-bar');
  const amountEl = document.getElementById('verdict-amount');
  const headlineEl = document.getElementById('verdict-headline');
  const summaryEl = document.getElementById('verdict-summary');
  const vendorEl = document.getElementById('verdict-vendor');
  const invNumEl = document.getElementById('verdict-inv-num');
  const poNumEl = document.getElementById('verdict-po-num');
  const actionEl = document.getElementById('verdict-action');
  const itemsContainer = document.getElementById('items-list');
  const policiesContainer = document.getElementById('policies-list');

  amountEl.innerText = `$${result.total_due.toLocaleString(undefined, { minimumFractionDigits: 2 })}`;

  if (d === 'APPROVED') {
    bar.className = 'h-1 bg-emerald-500 transition-all duration-500';
    badge.className = 'verdict-badge inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200';
    badge.innerHTML = `<i data-lucide="check-circle" class="w-3.5 h-3.5"></i><span>Ready to Pay</span>`;
  } else if (d === 'FLAGGED_FOR_REVIEW') {
    bar.className = 'h-1 bg-amber-500 transition-all duration-500';
    badge.className = 'verdict-badge inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-amber-50 text-amber-700 border border-amber-200';
    badge.innerHTML = `<i data-lucide="alert-triangle" class="w-3.5 h-3.5"></i><span>Needs Review</span>`;
  } else {
    bar.className = 'h-1 bg-rose-500 transition-all duration-500';
    badge.className = 'verdict-badge inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-rose-50 text-rose-700 border border-rose-200';
    badge.innerHTML = `<i data-lucide="x-circle" class="w-3.5 h-3.5"></i><span>Do Not Pay</span>`;
  }

  headlineEl.innerText = result.headline || 'Review complete';
  summaryEl.innerText = result.executive_summary || '';
  vendorEl.innerText = result.vendor_name || 'Unknown';
  invNumEl.innerText = result.invoice_number || 'N/A';
  poNumEl.innerText = result.po_number || 'None';
  actionEl.innerText = result.recommended_action || 'Review needed';

  // Line items
  const matches = result.line_item_matches || [];
  if (matches.length === 0) {
    itemsContainer.innerHTML = `<p class="py-3 text-slate-400 text-xs">No itemized line details found.</p>`;
  } else {
    itemsContainer.innerHTML = matches.map(m => {
      const item = m.invoice_item;
      const hasPriceHike = m.unit_price_diff > 0.01;
      return `
        <div class="py-3 flex items-start justify-between">
          <div class="space-y-0.5">
            <p class="font-medium text-slate-900 text-[13px]">${item.description}</p>
            <p class="text-xs text-slate-400">
              ${m.qty_billed} × $${m.unit_price_billed.toFixed(2)}
              ${m.matched_po_item ? `<span class="text-slate-400">· PO rate: $${m.unit_price_contracted.toFixed(2)}</span>` : ''}
            </p>
            ${hasPriceHike ? `<p class="text-xs text-rose-600 font-medium">⚠️ Price increased by $${m.unit_price_diff.toFixed(2)} (+${m.unit_price_pct_diff}%)</p>` : ''}
          </div>
          <span class="font-bold text-slate-900 text-sm tabular-nums">$${m.amount_billed.toFixed(2)}</span>
        </div>
      `;
    }).join('');
  }

  // Policy checks
  const rules = result.rules_evaluated || [];
  if (rules.length === 0) {
    policiesContainer.innerHTML = `<p class="py-3 text-slate-400 text-xs">No policies evaluated.</p>`;
  } else {
    policiesContainer.innerHTML = rules.map(r => {
      const passed = r.status === 'PASS' || r.status === 'PASS_WITH_WARNING';
      const icon = passed ? 'check-circle' : 'x-circle';
      const color = passed ? 'text-emerald-500' : 'text-rose-500';
      return `
        <div class="py-3 flex items-start gap-3">
          <i data-lucide="${icon}" class="w-4 h-4 ${color} flex-shrink-0 mt-0.5"></i>
          <div class="space-y-0.5 flex-1 min-w-0">
            <p class="text-[13px] font-medium text-slate-800">${r.name}</p>
            <p class="text-xs text-slate-500 leading-relaxed">${r.detail}</p>
          </div>
        </div>
      `;
    }).join('');
  }

  lucide.createIcons();
}

// ===== Collapsible Sections =====
function initCollapsibles() {
  const toggleItems = document.getElementById('toggle-items');
  const itemsContainer = document.getElementById('items-container');
  const itemsChevron = document.getElementById('items-chevron');

  const togglePolicies = document.getElementById('toggle-policies');
  const policiesContainer = document.getElementById('policies-container');
  const policiesChevron = document.getElementById('policies-chevron');

  toggleItems?.addEventListener('click', () => {
    itemsExpanded = !itemsExpanded;
    itemsContainer.classList.toggle('hidden', !itemsExpanded);
    if (itemsChevron) itemsChevron.style.transform = itemsExpanded ? '' : 'rotate(-90deg)';
  });

  togglePolicies?.addEventListener('click', () => {
    policiesExpanded = !policiesExpanded;
    policiesContainer.classList.toggle('hidden', !policiesExpanded);
    if (policiesChevron) policiesChevron.style.transform = policiesExpanded ? '' : 'rotate(-90deg)';
  });
}

// ===== Approve & Hold Handlers =====
function handleApprove() {
  if (!currentReviewResult) return;
  const r = currentReviewResult;
  const invNum = r.invoice_number || 'Invoice';
  const amount = `$${r.total_due.toLocaleString(undefined, { minimumFractionDigits: 2 })}`;
  const vendor = r.vendor_name || 'the vendor';

  showToast(`${invNum} approved & payment scheduled`, 'success');
  showCompletion(
    'approved',
    'Invoice Approved',
    `${invNum} (${amount}) from ${vendor} has been approved. Payment is scheduled and the invoice preview is closed.`
  );
}

function handleCancel() {
  if (!currentReviewResult) return;
  const invNum = currentReviewResult.invoice_number || 'Invoice';

  showToast(`${invNum} placed on hold`, 'warning');
  showCompletion(
    'held',
    'Invoice on Hold',
    `${invNum} has been paused. No payment will be released until discrepancies are resolved.`
  );
}

// ===== PO Modal & Creation =====
function initPOModal() {
  const modal = document.getElementById('create-po-modal');
  const btnOpen = document.getElementById('btn-open-create-po');
  const btnClose = document.getElementById('btn-close-po-modal');
  const btnCancel = document.getElementById('btn-cancel-po');
  const btnAddItem = document.getElementById('btn-add-po-item');
  const itemsContainer = document.getElementById('po-items-container');
  const form = document.getElementById('form-create-po');
  const totalDisplay = document.getElementById('po-estimated-total');

  const show = () => {
    modal.classList.remove('hidden');
    if (itemsContainer && itemsContainer.children.length === 0) {
      addPOItemRow('', 1, 100.00);
    }
  };
  const hide = () => modal.classList.add('hidden');

  btnOpen?.addEventListener('click', show);
  btnClose?.addEventListener('click', hide);
  btnCancel?.addEventListener('click', hide);

  modal?.addEventListener('click', (e) => {
    if (e.target === modal) hide();
  });

  function calculatePOTotal() {
    let grandTotal = 0;
    const rows = itemsContainer?.querySelectorAll('.po-item-row') || [];
    rows.forEach(row => {
      const qty = parseFloat(row.querySelector('.po-item-qty')?.value || 0);
      const price = parseFloat(row.querySelector('.po-item-price')?.value || 0);
      const subtotal = qty * price;
      grandTotal += subtotal;
      const subDisplay = row.querySelector('.po-item-subtotal');
      if (subDisplay) {
        subDisplay.innerText = `$${subtotal.toLocaleString(undefined, { minimumFractionDigits: 2 })}`;
      }
    });
    if (totalDisplay) {
      totalDisplay.innerText = `$${grandTotal.toLocaleString(undefined, { minimumFractionDigits: 2 })}`;
    }
  }

  function addPOItemRow(desc = '', qty = 1, price = 100.00) {
    if (!itemsContainer) return;
    const row = document.createElement('div');
    row.className = 'po-item-row p-3 rounded-xl border border-slate-200 bg-slate-50/60 space-y-2 relative transition-all';
    row.innerHTML = `
      <div class="flex items-center gap-2">
        <input type="text" class="po-item-desc input-field flex-1 px-3 py-1.5 border border-slate-200 rounded-lg text-slate-900 text-xs bg-white focus:border-blue-500" placeholder="Item description (e.g. Dell Monitor 27-inch)" value="${desc}" required>
        <button type="button" class="btn-remove-po-item text-slate-400 hover:text-rose-600 p-1 rounded transition-colors" title="Remove item">
          <i data-lucide="trash-2" class="w-3.5 h-3.5"></i>
        </button>
      </div>
      <div class="grid grid-cols-3 gap-2 items-center">
        <div class="flex items-center gap-1.5 bg-white border border-slate-200 rounded-lg px-2 py-1">
          <span class="text-[11px] text-slate-400 font-medium">Qty:</span>
          <input type="number" min="1" value="${qty}" class="po-item-qty w-full text-xs text-slate-900 border-none p-0 focus:outline-none" required>
        </div>
        <div class="flex items-center gap-1.5 bg-white border border-slate-200 rounded-lg px-2 py-1">
          <span class="text-[11px] text-slate-400 font-medium">Rate ($):</span>
          <input type="number" step="0.01" min="0" value="${price.toFixed(2)}" class="po-item-price w-full text-xs text-slate-900 font-mono border-none p-0 focus:outline-none" required>
        </div>
        <div class="text-right">
          <span class="text-[11px] text-slate-400 block text-right">Subtotal</span>
          <span class="po-item-subtotal text-xs font-bold text-slate-800 font-mono tabular-nums">$0.00</span>
        </div>
      </div>
    `;

    const qtyInput = row.querySelector('.po-item-qty');
    const priceInput = row.querySelector('.po-item-price');
    qtyInput?.addEventListener('input', calculatePOTotal);
    priceInput?.addEventListener('input', calculatePOTotal);

    const btnRemove = row.querySelector('.btn-remove-po-item');
    btnRemove?.addEventListener('click', () => {
      const allRows = itemsContainer.querySelectorAll('.po-item-row');
      if (allRows.length > 1) {
        row.remove();
        calculatePOTotal();
      } else {
        showToast('Purchase Order must have at least one line item', 'info');
      }
    });

    itemsContainer.appendChild(row);
    lucide.createIcons();
    calculatePOTotal();
  }

  btnAddItem?.addEventListener('click', () => {
    addPOItemRow('', 1, 100.00);
  });

  // Default initial row
  addPOItemRow('Dell UltraSharp 27-inch Monitor', 1, 350.00);

  form?.addEventListener('submit', async (e) => {
    e.preventDefault();
    const poNum = document.getElementById('new-po-number').value.trim();
    const vendor = document.getElementById('new-po-vendor').value.trim();

    const lineItems = [];
    const rows = itemsContainer?.querySelectorAll('.po-item-row') || [];
    rows.forEach(row => {
      const desc = row.querySelector('.po-item-desc')?.value.trim();
      const qty = parseInt(row.querySelector('.po-item-qty')?.value || 1, 10);
      const price = parseFloat(row.querySelector('.po-item-price')?.value || 0);
      if (desc && qty > 0) {
        lineItems.push({
          description: desc,
          quantity: qty,
          unit_price: price
        });
      }
    });

    if (lineItems.length === 0) {
      showToast('Please add at least one line item with a description', 'warning');
      return;
    }

    try {
      const res = await fetch('/api/pos', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          po_number: poNum,
          vendor_name: vendor,
          line_items: lineItems
        })
      });

      if (res.ok) {
        hide();
        form.reset();
        itemsContainer.innerHTML = '';
        addPOItemRow('', 1, 100.00);
        showToast(`Purchase order ${poNum} created with ${lineItems.length} items!`, 'success');
        loadPOs();
      } else {
        const errData = await res.json();
        showToast('Error: ' + (errData.detail || 'Could not save PO'), 'error');
      }
    } catch (err) {
      showToast('Failed to create PO: ' + err.message, 'error');
    }
  });
}

// ===== Load Purchase Orders =====
async function loadPOs() {
  try {
    const res = await fetch('/api/pos');
    const pos = await res.json();
    const container = document.getElementById('pos-list');
    if (!container) return;

    if (pos.length === 0) {
      container.innerHTML = `
        <div class="text-center py-12 text-slate-400 bg-white rounded-xl border border-slate-200/80 p-8">
          <i data-lucide="inbox" class="w-8 h-8 mx-auto mb-2 text-slate-300"></i>
          <p class="text-sm">No purchase orders found in database.</p>
        </div>
      `;
      lucide.createIcons();
      return;
    }

    container.innerHTML = pos.map(po => {
      const pct = po.total_amount > 0 ? Math.round((1 - po.remaining_balance / po.total_amount) * 100) : 0;
      const statusColor = po.status === 'FULFILLED' ? 'text-emerald-600 bg-emerald-50 border-emerald-200' : po.status === 'PARTIALLY_BILLED' ? 'text-amber-600 bg-amber-50 border-amber-200' : 'text-blue-600 bg-blue-50 border-blue-200';
      return `
        <div class="po-card bg-white border border-slate-200/80 rounded-xl p-5 shadow-xs">
          <div class="flex items-start justify-between mb-3">
            <div>
              <div class="flex items-center gap-2 mb-1">
                <span class="font-bold text-slate-900 text-sm font-mono">${po.po_number}</span>
                <span class="text-[11px] font-semibold px-2 py-0.5 rounded-full border ${statusColor}">${po.status.replace('_', ' ')}</span>
              </div>
              <p class="text-sm text-slate-700 font-medium">${po.vendor_name}</p>
            </div>
            <div class="text-right">
              <p class="font-bold text-slate-900 text-sm tabular-nums">$${po.remaining_balance.toLocaleString(undefined, { minimumFractionDigits: 2 })} open</p>
              <p class="text-xs text-slate-400">Total: $${po.total_amount.toLocaleString(undefined, { minimumFractionDigits: 2 })}</p>
            </div>
          </div>
          <div class="w-full bg-slate-100 rounded-full h-1.5 mb-2.5">
            <div class="h-1.5 rounded-full ${pct >= 100 ? 'bg-emerald-500' : pct > 0 ? 'bg-blue-500' : 'bg-slate-200'}" style="width: ${pct}%; transition: width 0.5s ease;"></div>
          </div>
          <p class="text-xs text-slate-500">${(po.line_items || []).map(it => `${it.quantity}× ${it.description} ($${it.unit_price.toFixed(2)})`).join(', ')}</p>
        </div>
      `;
    }).join('');
    lucide.createIcons();
  } catch (err) {
    console.error('PO load error:', err);
  }
}

// ===== Load Review History =====
async function loadHistory() {
  try {
    const res = await fetch('/api/history');
    const data = await res.json();
    const runs = data.runs || [];
    const metrics = data.metrics || {};
    const tbody = document.getElementById('history-rows');

    // Update Dashboard Metrics Cards
    const totalEl = document.getElementById('metric-total');
    const approvedEl = document.getElementById('metric-approved');
    const flaggedEl = document.getElementById('metric-flagged');
    const spendEl = document.getElementById('metric-spend');

    if (totalEl) totalEl.innerText = metrics.total_runs || 0;
    if (approvedEl) approvedEl.innerText = metrics.approved || 0;
    if (flaggedEl) flaggedEl.innerText = (metrics.flagged || 0) + (metrics.rejected || 0);
    if (spendEl) spendEl.innerText = `$${(metrics.total_approved_spend_usd || 0).toLocaleString(undefined, { minimumFractionDigits: 2 })}`;

    if (!tbody) return;

    if (runs.length === 0) {
      tbody.innerHTML = `<tr><td colspan="6" class="text-center py-8 text-slate-400 text-sm">No reviews yet. Select a sample invoice to get started.</td></tr>`;
      return;
    }

    tbody.innerHTML = runs.map(r => {
      let badge = 'text-emerald-700 bg-emerald-50 border-emerald-200';
      let label = 'Ready to pay';
      if (r.decision === 'FLAGGED_FOR_REVIEW') {
        badge = 'text-amber-700 bg-amber-50 border-amber-200';
        label = 'Needs review';
      } else if (r.decision === 'REJECTED') {
        badge = 'text-rose-700 bg-rose-50 border-rose-200';
        label = 'Rejected';
      }

      const time = new Date(r.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });

      return `
        <tr class="history-row hover:bg-slate-50/70 transition-colors">
          <td class="px-5 py-3 text-slate-400 font-mono text-xs">${time}</td>
          <td class="px-5 py-3 font-medium text-slate-900">${r.invoice_number || 'N/A'}</td>
          <td class="px-5 py-3 text-slate-600">${r.vendor_name || 'Unknown'}</td>
          <td class="px-5 py-3 font-mono text-blue-600 text-xs">${r.po_number || '—'}</td>
          <td class="px-5 py-3 text-right font-mono font-bold text-slate-900 tabular-nums">$${r.total_due.toFixed(2)}</td>
          <td class="px-5 py-3 text-center">
            <span class="text-[11px] px-2.5 py-0.5 rounded-full border font-semibold ${badge}">${label}</span>
          </td>
        </tr>
      `;
    }).join('');
  } catch (err) {
    console.error('History load error:', err);
  }
}

// ===== Keyboard Shortcuts =====
function initKeyboardShortcuts() {
  window.addEventListener('keydown', (e) => {
    // If typing in input, ignore
    if (['INPUT', 'TEXTAREA'].includes(e.target.tagName)) return;

    if (e.key === 'Escape') {
      const modal = document.getElementById('create-po-modal');
      if (modal && !modal.classList.contains('hidden')) {
        modal.classList.add('hidden');
      }
    } else if (['1', '2', '3', '4', '5', '6'].includes(e.key)) {
      const idx = parseInt(e.key) - 1;
      if (SCENARIOS[idx]) {
        selectSample(SCENARIOS[idx].filename);
      }
    }
  });
}
