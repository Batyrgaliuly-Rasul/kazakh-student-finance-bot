/**
 * Қаржы Көмекші — Telegram Mini App (қазақ тілінде)
 * Telegram WebApp SDK, тақырыпқа автоматты бейімделу, Chart.js және API интеграциясы.
 */

const tg = window.Telegram?.WebApp || null;

const KAZAKH_MONTHS = [
  "Қаңтар",
  "Ақпан",
  "Наурыз",
  "Сәуір",
  "Мамыр",
  "Маусым",
  "Шілде",
  "Тамыз",
  "Қыркүйек",
  "Қазан",
  "Қараша",
  "Желтоқсан",
];

let dashboardData = null;
let selectedCategory = "тамақтану";
let chartType = "doughnut";
let chartInstance = null;
let currentTab = "home";

// ==================== TELEGRAM ТАҚЫРЫБЫ ЖӘНЕ HAPTIC ====================

function applyTelegramTheme() {
  if (!tg) return;
  const params = tg.themeParams || {};
  const root = document.documentElement;

  const map = {
    "--bg-color": params.bg_color,
    "--secondary-bg": params.secondary_bg_color || params.section_bg_color,
    "--text-color": params.text_color,
    "--hint-color": params.hint_color,
    "--button-color": params.button_color,
    "--button-text": params.button_text_color,
    "--accent-color": params.accent_text_color || params.button_color,
    "--danger-color": params.destructive_text_color,
  };

  Object.entries(map).forEach(([cssVar, value]) => {
    if (value) root.style.setProperty(cssVar, value);
  });

  if (params.bg_color && typeof tg.setHeaderColor === "function") {
    try {
      tg.setHeaderColor(params.bg_color);
    } catch (_) {}
  }

  if (dashboardData && currentTab === "stats") {
    renderChart();
  }
}

function haptic(type = "light") {
  try {
    if (tg?.HapticFeedback) {
      if (type === "success" || type === "error" || type === "warning") {
        tg.HapticFeedback.notificationOccurred(type);
      } else {
        tg.HapticFeedback.impactOccurred(type);
      }
    }
  } catch (_) {}
}

// ==================== КӨМЕКШІ ФУНКЦИЯЛАР ====================

function formatTenge(amount) {
  const num = Math.round(Number(amount) || 0);
  return `${num.toString().replace(/\B(?=(\d{3})+(?!\d))/g, " ")} ₸`;
}

function formatDateTime(isoString) {
  if (!isoString) return "";
  const datePart = isoString.slice(0, 10);
  const timePart = isoString.slice(11, 16);
  const [, month, day] = datePart.split("-");
  const monthName = KAZAKH_MONTHS[parseInt(month, 10) - 1] || month;
  return `${parseInt(day, 10)} ${monthName.toLowerCase()}, ${timePart}`;
}

function escapeHtml(text) {
  const div = document.createElement("div");
  div.textContent = text || "";
  return div.innerHTML;
}

function showToast(message) {
  const toast = document.getElementById("toast");
  toast.textContent = message;
  toast.classList.remove("hidden");
  clearTimeout(showToast._timer);
  showToast._timer = setTimeout(() => {
    toast.classList.add("hidden");
  }, 2400);
}

function showError(message) {
  const banner = document.getElementById("error-banner");
  if (!message) {
    banner.classList.add("hidden");
    banner.textContent = "";
    return;
  }
  banner.textContent = message;
  banner.classList.remove("hidden");
}

// ==================== API СҰРАНЫСТАРЫ ====================

async function apiRequest(path, options = {}) {
  const headers = {
    "Content-Type": "application/json",
    ...(options.headers || {}),
  };

  if (tg?.initData) {
    headers["X-Telegram-Init-Data"] = tg.initData;
  }

  const response = await fetch(path, { ...options, headers });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.detail || "Сервермен байланыс кезінде қате шықты.");
  }
  return data;
}

async function loadDashboard() {
  try {
    showError("");
    dashboardData = await apiRequest("/api/dashboard");
    document.getElementById("loading-view").classList.add("hidden");
    document.getElementById("app-content").classList.remove("hidden");
    renderAll();
  } catch (err) {
    document.getElementById("loading-view").classList.add("hidden");
    showError(err.message);
  }
}

// ==================== РЕНДЕРИНГ ====================

function renderAll() {
  if (!dashboardData) return;

  const now = new Date();
  document.getElementById("month-badge").textContent = `${KAZAKH_MONTHS[now.getMonth()]} ${now.getFullYear()}`;
  document.getElementById("greeting-text").textContent = `Сәлем, ${dashboardData.user.first_name}!`;

  renderHome();
  renderStats();
  renderAdvice();
  renderModalCategories();
}

function renderHome() {
  const m = dashboardData.metrics;

  // Айлық бюджет картасы
  const remEl = document.getElementById("remaining-budget-value");
  remEl.textContent = m.monthly_budget > 0 ? formatTenge(m.remaining_budget) : "Бюджет жоқ";
  remEl.classList.toggle("text-red-500", m.is_over_monthly);

  document.getElementById("month-spent-value").textContent = formatTenge(m.month_spent);
  document.getElementById("month-budget-value").textContent = formatTenge(m.monthly_budget);

  const monthBar = document.getElementById("month-progress-bar");
  monthBar.style.width = `${Math.min(100, m.month_progress)}%`;
  monthBar.className = `h-full rounded-full transition-all duration-500 ${
    m.is_over_monthly ? "bg-red-500" : m.month_progress >= 80 ? "bg-amber-500" : "bg-blue-500"
  }`;

  // Күнделікті лимит картасы
  document.getElementById("days-left-text").textContent = `Ай соңына дейін: ${m.days_left} күн`;
  document.getElementById("daily-limit-badge").textContent =
    m.monthly_budget > 0 ? formatTenge(m.daily_limit) : "—";
  document.getElementById("today-spent-value").textContent = formatTenge(m.today_spent);

  const dailyBar = document.getElementById("daily-progress-bar");
  dailyBar.style.width = `${Math.min(100, m.daily_progress)}%`;

  const todayRemEl = document.getElementById("today-remaining-text");
  if (m.monthly_budget <= 0) {
    dailyBar.className = "h-full rounded-full transition-all duration-500 bg-slate-400";
    todayRemEl.textContent = "Алдымен бюджетті орнатыңыз";
    todayRemEl.className = "font-semibold text-hint";
  } else if (m.is_over_daily) {
    dailyBar.className = "h-full rounded-full transition-all duration-500 bg-red-500";
    todayRemEl.textContent = `Асып кетті: ${formatTenge(Math.abs(m.today_remaining))}`;
    todayRemEl.className = "font-semibold text-red-500";
  } else if (m.daily_progress >= 80) {
    dailyBar.className = "h-full rounded-full transition-all duration-500 bg-amber-500";
    todayRemEl.textContent = `Қалғаны: ${formatTenge(m.today_remaining)}`;
    todayRemEl.className = "font-semibold text-amber-500";
  } else {
    dailyBar.className = "h-full rounded-full transition-all duration-500 bg-emerald-500";
    todayRemEl.textContent = `Қалғаны: ${formatTenge(m.today_remaining)}`;
    todayRemEl.className = "font-semibold text-emerald-500";
  }

  // Бүгінгі шығындар
  const todayList = document.getElementById("today-expenses-list");
  if (!dashboardData.today_expenses.length) {
    todayList.innerHTML = `<p class="text-xs text-hint text-center py-4">Бүгін әзірге шығын тіркелмеген 🎉</p>`;
    return;
  }

  todayList.innerHTML = dashboardData.today_expenses
    .slice(0, 6)
    .map(
      (item) => `
      <div class="flex items-center justify-between py-2 border-b last:border-b-0" style="border-color: var(--border-color);">
        <div class="flex items-center gap-3 min-w-0">
          <div class="w-10 h-10 rounded-xl flex items-center justify-center text-lg shrink-0" style="background-color: ${item.category_color}22;">
            ${item.category_icon}
          </div>
          <div class="min-w-0">
            <div class="text-sm font-semibold truncate">${escapeHtml(item.category_name)}</div>
            <div class="text-xs text-hint truncate">${
              item.comment ? escapeHtml(item.comment) : item.created_at.slice(11, 16)
            }</div>
          </div>
        </div>
        <div class="text-sm font-bold shrink-0 ml-2">-${formatTenge(item.amount)}</div>
      </div>
    `
    )
    .join("");
}

function renderStats() {
  const stats = dashboardData.category_stats;
  const recent = dashboardData.recent_expenses;

  document.getElementById("recent-count-badge").textContent = `${recent.length} жазба`;

  const emptyState = document.getElementById("chart-empty-state");
  const chartWrapper = document.getElementById("chart-wrapper");

  if (!stats.length) {
    emptyState.classList.remove("hidden");
    chartWrapper.classList.add("hidden");
    if (chartInstance) {
      chartInstance.destroy();
      chartInstance = null;
    }
  } else {
    emptyState.classList.add("hidden");
    chartWrapper.classList.remove("hidden");
    renderChart();
  }

  // Санаттар тізімі
  const breakdownEl = document.getElementById("category-breakdown-list");
  breakdownEl.innerHTML = stats
    .map(
      (cat) => `
      <div class="flex items-center justify-between text-sm">
        <div class="flex items-center gap-2.5">
          <span class="w-3 h-3 rounded-full shrink-0" style="background-color: ${cat.color};"></span>
          <span>${cat.icon} ${escapeHtml(cat.name)}</span>
        </div>
        <div class="font-semibold">
          ${formatTenge(cat.total)} <span class="text-xs text-hint font-normal">(${cat.percent}%)</span>
        </div>
      </div>
    `
    )
    .join("");

  // Соңғы операциялар тізімі (өшіру батырмасымен)
  const recentEl = document.getElementById("recent-expenses-list");
  if (!recent.length) {
    recentEl.innerHTML = `<p class="text-xs text-hint text-center py-4">Операциялар тізімі бос.</p>`;
    return;
  }

  recentEl.innerHTML = recent
    .map(
      (item) => `
      <div class="flex items-center justify-between py-2.5 border-b last:border-b-0" style="border-color: var(--border-color);">
        <div class="flex items-center gap-3 min-w-0">
          <div class="w-10 h-10 rounded-xl flex items-center justify-center text-lg shrink-0" style="background-color: ${item.category_color}22;">
            ${item.category_icon}
          </div>
          <div class="min-w-0">
            <div class="text-sm font-semibold truncate">${escapeHtml(item.category_name)}</div>
            <div class="text-xs text-hint truncate">
              ${item.comment ? `${escapeHtml(item.comment)} • ` : ""}${formatDateTime(item.created_at)}
            </div>
          </div>
        </div>
        <div class="flex items-center gap-2 shrink-0 ml-2">
          <span class="text-sm font-bold">-${formatTenge(item.amount)}</span>
          <button
            class="delete-expense-btn w-8 h-8 rounded-xl flex items-center justify-center text-xs text-red-500 bg-red-500/10 active:scale-90 transition-transform"
            data-id="${item.id}"
            title="Өшіру"
          >🗑</button>
        </div>
      </div>
    `
    )
    .join("");

  recentEl.querySelectorAll(".delete-expense-btn").forEach((btn) => {
    btn.addEventListener("click", () => handleDeleteExpense(Number(btn.dataset.id)));
  });
}

function renderChart() {
  const stats = dashboardData?.category_stats || [];
  if (!stats.length) return;

  const ctx = document.getElementById("expenses-chart").getContext("2d");
  const textColor = getComputedStyle(document.documentElement).getPropertyValue("--text-color").trim() || "#111827";
  const hintColor = getComputedStyle(document.documentElement).getPropertyValue("--hint-color").trim() || "#6b7280";

  if (chartInstance) {
    chartInstance.destroy();
  }

  const labels = stats.map((s) => `${s.icon} ${s.name}`);
  const values = stats.map((s) => s.total);
  const colors = stats.map((s) => s.color);

  chartInstance = new Chart(ctx, {
    type: chartType,
    data: {
      labels,
      datasets: [
        {
          label: "Шығын (₸)",
          data: values,
          backgroundColor: colors,
          borderWidth: chartType === "doughnut" ? 2 : 0,
          borderRadius: chartType === "bar" ? 8 : 0,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: true,
      plugins: {
        legend: {
          display: false,
        },
        tooltip: {
          callbacks: {
            label: (context) => ` ${formatTenge(context.raw)}`,
          },
        },
      },
      scales:
        chartType === "bar"
          ? {
              x: {
                ticks: { color: hintColor, font: { size: 11 } },
                grid: { display: false },
              },
              y: {
                ticks: { color: hintColor, font: { size: 11 } },
                grid: { color: "rgba(148, 163, 184, 0.15)" },
              },
            }
          : undefined,
      cutout: chartType === "doughnut" ? "64%" : undefined,
      color: textColor,
    },
  });
}

function renderAdvice() {
  const m = dashboardData.metrics;
  const advice = dashboardData.advice;

  const budgetInput = document.getElementById("budget-input");
  if (m.monthly_budget > 0 && document.activeElement !== budgetInput) {
    budgetInput.value = Math.round(m.monthly_budget);
  }

  document.getElementById("advice-summary").textContent = advice.summary;

  const listEl = document.getElementById("advice-cards-list");
  listEl.innerHTML = advice.tips
    .map((tip) => {
      const accentBorder =
        tip.type === "warning"
          ? "border-amber-500/40 bg-amber-500/10"
          : tip.type === "info"
          ? "border-blue-500/40 bg-blue-500/10"
          : "border-emerald-500/30 bg-emerald-500/5";
      const icon = tip.type === "warning" ? "⚠️" : tip.type === "info" ? "🎯" : "✅";
      return `
        <div class="p-3.5 rounded-2xl border ${accentBorder}">
          <div class="text-sm font-bold mb-1">${icon} ${escapeHtml(tip.title)}</div>
          <p class="text-xs leading-relaxed text-hint">${escapeHtml(tip.text)}</p>
        </div>
      `;
    })
    .join("");
}

function renderModalCategories() {
  const grid = document.getElementById("modal-categories-grid");
  grid.innerHTML = dashboardData.categories
    .map(
      (cat) => `
      <button
        type="button"
        class="cat-tile ${cat.key === selectedCategory ? "selected" : ""} p-2.5 rounded-2xl flex flex-col items-center justify-center gap-1"
        data-category="${cat.key}"
      >
        <span class="text-2xl leading-none">${cat.icon}</span>
        <span class="text-xs font-semibold truncate w-full text-center">${escapeHtml(cat.name)}</span>
      </button>
    `
    )
    .join("");

  grid.querySelectorAll(".cat-tile").forEach((btn) => {
    btn.addEventListener("click", () => {
      selectedCategory = btn.dataset.category;
      haptic("light");
      renderModalCategories();
    });
  });
}

// ==================== ОҚИҒАЛАР ЖӘНЕ ӘРЕКЕТТЕР ====================

function switchTab(tabName) {
  currentTab = tabName;
  haptic("light");

  ["home", "stats", "advice"].forEach((t) => {
    document.getElementById(`tab-${t}`).classList.toggle("hidden", t !== tabName);
  });

  document.querySelectorAll(".nav-item").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.tab === tabName);
  });

  const titles = {
    home: "Қаржы Көмекші",
    stats: "Статистика",
    advice: "Бюджет және кеңестер",
  };
  document.getElementById("header-title").textContent = titles[tabName] || "Қаржы Көмекші";

  if (tabName === "stats" && dashboardData?.category_stats?.length) {
    setTimeout(renderChart, 40);
  }
}

function openAddModal() {
  haptic("light");
  document.getElementById("add-expense-modal").classList.remove("hidden");
  const amountInput = document.getElementById("expense-amount-input");
  amountInput.value = "";
  document.getElementById("expense-comment-input").value = "";
  setTimeout(() => amountInput.focus(), 120);
}

function closeAddModal() {
  document.getElementById("add-expense-modal").classList.add("hidden");
}

async function handleAddExpense(event) {
  event.preventDefault();
  const amountInput = document.getElementById("expense-amount-input");
  const commentInput = document.getElementById("expense-comment-input");
  const submitBtn = document.getElementById("submit-expense-btn");

  const amount = parseFloat(amountInput.value);
  if (!amount || amount <= 0) {
    showToast("Дұрыс сома енгізіңіз!");
    return;
  }

  submitBtn.disabled = true;
  submitBtn.textContent = "Сақталуда...";

  try {
    const res = await apiRequest("/api/expenses", {
      method: "POST",
      body: JSON.stringify({
        category: selectedCategory,
        amount,
        comment: commentInput.value.trim(),
      }),
    });
    dashboardData = res.dashboard;
    renderAll();
    closeAddModal();
    haptic("success");
    showToast("Шығын сәтті қосылды! ✅");
  } catch (err) {
    haptic("error");
    showToast(err.message);
  } finally {
    submitBtn.disabled = false;
    submitBtn.textContent = "Сақтау";
  }
}

async function handleDeleteExpense(expenseId) {
  const confirmed = window.confirm("Бұл шығынды өшіргіңіз келе ме?");
  if (!confirmed) return;

  try {
    const res = await apiRequest(`/api/expenses/${expenseId}`, {
      method: "DELETE",
    });
    dashboardData = res.dashboard;
    renderAll();
    haptic("success");
    showToast("Шығын өшірілді 🗑");
  } catch (err) {
    haptic("error");
    showToast(err.message);
  }
}

async function handleSaveBudget(amountOverride = null) {
  const input = document.getElementById("budget-input");
  const amount = amountOverride !== null ? amountOverride : parseFloat(input.value);

  if (!amount || amount <= 0) {
    showToast("Дұрыс бюджет сомасын енгізіңіз!");
    return;
  }

  try {
    const res = await apiRequest("/api/budget", {
      method: "PUT",
      body: JSON.stringify({ monthly_budget: amount }),
    });
    dashboardData = res.dashboard;
    input.value = Math.round(amount);
    renderAll();
    haptic("success");
    showToast(`Бюджет сақталды: ${formatTenge(amount)} 🎯`);
  } catch (err) {
    haptic("error");
    showToast(err.message);
  }
}

// ==================== ИНИЦИАЛИЗАЦИЯ ====================

function initApp() {
  if (tg) {
    tg.ready();
    tg.expand();
    applyTelegramTheme();
    tg.onEvent("themeChanged", applyTelegramTheme);
  }

  // Навигация
  document.querySelectorAll(".nav-item").forEach((btn) => {
    btn.addEventListener("click", () => switchTab(btn.dataset.tab));
  });

  document.getElementById("quick-budget-btn").addEventListener("click", () => switchTab("advice"));
  document.getElementById("go-stats-btn").addEventListener("click", () => switchTab("stats"));

  // Модалды терезе
  document.getElementById("open-add-modal-btn").addEventListener("click", openAddModal);
  document.getElementById("close-add-modal-btn").addEventListener("click", closeAddModal);
  document.getElementById("add-expense-modal").addEventListener("click", (e) => {
    if (e.target.id === "add-expense-modal") closeAddModal();
  });
  document.getElementById("add-expense-form").addEventListener("submit", handleAddExpense);

  document.querySelectorAll(".quick-amt-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.getElementById("expense-amount-input").value = btn.dataset.amount;
      haptic("light");
    });
  });

  // Диаграмма түрін ауыстыру
  const doughnutBtn = document.getElementById("chart-doughnut-btn");
  const barBtn = document.getElementById("chart-bar-btn");

  doughnutBtn.addEventListener("click", () => {
    chartType = "doughnut";
    doughnutBtn.className = "px-2.5 py-1 rounded-lg btn-primary";
    barBtn.className = "px-2.5 py-1 rounded-lg text-hint";
    haptic("light");
    renderChart();
  });

  barBtn.addEventListener("click", () => {
    chartType = "bar";
    barBtn.className = "px-2.5 py-1 rounded-lg btn-primary";
    doughnutBtn.className = "px-2.5 py-1 rounded-lg text-hint";
    haptic("light");
    renderChart();
  });

  // Бюджет баптау
  document.getElementById("save-budget-btn").addEventListener("click", () => handleSaveBudget());
  document.querySelectorAll(".budget-preset-btn").forEach((btn) => {
    btn.addEventListener("click", () => handleSaveBudget(Number(btn.dataset.amount)));
  });

  loadDashboard();
}

document.addEventListener("DOMContentLoaded", initApp);
