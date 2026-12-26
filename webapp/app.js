/**
 * Қаржы Көмекші — Telegram Mini App (Қазақша / Русский)
 * Open UI fintech patterns (Revolut / Wise / Cash App):
 * - Smooth animated numeric counters (tabular-nums)
 * - Dynamic scaling amount input + wiggle validation
 * - Non-blocking 2-tap inline delete confirmation
 * - Reduced-motion accessible transitions
 */

const tg = window.Telegram?.WebApp || null;
const prefersReducedMotion = window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches || false;

const I18N = {
  kk: {
    appTitle: "Қаржы Көмекші",
    tabTitles: {
      home: "Қаржы Көмекші",
      stats: "Статистика",
      transfers: "Аударымдар",
      advice: "Бюджет және кеңестер",
    },
    greeting: (name) => `Сәлем, ${name}!`,
    loading: "Деректер жүктелуде...",
    monthlyRemaining: "Айлық бюджет қалдығы",
    setupBtn: "Баптау ✎",
    noBudget: "Бюджет жоқ",
    spent: "Жұмсалды",
    budget: "Бюджет",
    dailyLimit: "Күнделікті лимит",
    daysLeft: (d) => `Ай соңына дейін: ${d} күн`,
    todaySpent: "Бүгін",
    setBudgetFirst: "Бюджетті орнатыңыз",
    overBy: (val) => `Асып кетті: ${val}`,
    leftAmount: (val) => `Қалғаны: ${val}`,
    addExpenseBtn: "Шығын қосу",
    todayExpenses: "Бүгінгі шығындар",
    allBtn: "Барлығы →",
    noTodayExpenses: "Бүгін әзірге шығын тіркелмеген 🎉",
    byCategory: "Санаттар бойынша",
    doughnut: "Шеңберлі",
    bar: "Бағаналы",
    chartEmpty: "Осы айда әзірге шығын жоқ. Алғашқы шығыныңызды қосыңыз!",
    recentOps: "Соңғы операциялар",
    recordsCount: (n) => `${n} жазба`,
    emptyOps: "Операциялар тізімі бос.",
    monthlyBudgetTitle: "Айлық бюджет",
    monthlyBudgetDesc: "Бюджетті енгізсеңіз, күнделікті лимит автоматты түрде есептеледі.",
    saveBtn: "Сақтау",
    savingBtn: "Сақталуда...",
    personalAdvice: "Жеке үнемдеу кеңестері",
    modalTitle: "Жаңа шығын қосу",
    amountLabel: "Сома (₸)",
    chooseCategory: "Санатты таңдаңыз",
    commentLabel: "Түсініктеме (міндетті емес)",
    commentPlaceholder: "Мысалы: Асханадан түскі ас",
    navHome: "Басты",
    navStats: "Есеп",
    navTransfers: "Аударым",
    navAdvice: "Кеңес",
    transfersOutTitle: "↗️ Жібердім",
    transfersInTitle: "↙️ Маған келді",
    addTransferOutBtn: "↗️ Жібердім",
    addTransferInBtn: "↙️ Маған келді",
    transfersPeopleTitle: "Адамдар бойынша",
    peopleCount: (n) => `${n} адам`,
    transfersHistoryTitle: "Аударымдар тарихы",
    filterAll: "Барлығы",
    noTransfers: "Адамдармен аударымдар әзірге жоқ. Kaspi/Halyk PDF жүктеңіз немесе қолмен қосыңыз!",
    timesCount: (n) => `${n} рет`,
    dirOutBtn: "↗️ Мен жібердім",
    dirInBtn: "↙️ Маған жіберді",
    recipientLabelOut: "Кімге аудардыңыз?",
    recipientLabelIn: "Кім жіберді?",
    recipientPlaceholder: "Мысалы: Еркебулан Т.",
    incomingAdded: "Келген аударым тіркелді! ↙️",
    invalidAmount: "Дұрыс сома енгізіңіз!",
    invalidBudget: "Дұрыс бюджет сомасын енгізіңіз!",
    expenseAdded: "Шығын сәтті қосылды! ✅",
    expenseDeleted: "Шығын өшірілді 🗑",
    tapAgainToDelete: "Өшіру үшін тағы басыңыз",
    budgetSaved: (val) => `Бюджет сақталды: ${val} 🎯`,
    langSwitched: "Тіл ауыстырылды: Қазақша 🇰🇿",
    serverError: "Сервермен байланыс кезінде қате шықты.",
    deleteTitle: "Өшіру",
    pdfTitle: "Kaspi / Halyk PDF үзінді",
    pdfDesc: "Шығындарды автоматты жүктеу",
    pdfBtn: "Жүктеу",
    pdfUploading: "Оқылуда...",
    pdfSuccess: (bank, added, skipped) =>
      skipped > 0
        ? `${bank}: +${added} шығын (қайталанған: ${skipped}) ✅`
        : `${bank}: +${added} шығын жүктелді ✅`,
    pdfAllDuplicates: (bank, skipped) => `${bank}: барлық ${skipped} жазба бұрын қосылған`,
    months: [
      "Қаңтар", "Ақпан", "Наурыз", "Сәуір", "Мамыр", "Маусым",
      "Шілде", "Тамыз", "Қыркүйек", "Қазан", "Қараша", "Желтоқсан",
    ],
  },
  ru: {
    appTitle: "Финансовый Помощник",
    tabTitles: {
      home: "Финансовый Помощник",
      stats: "Статистика",
      transfers: "Переводы людям",
      advice: "Бюджет и советы",
    },
    greeting: (name) => `Привет, ${name}!`,
    loading: "Загрузка данных...",
    monthlyRemaining: "Остаток бюджета на месяц",
    setupBtn: "Настроить ✎",
    noBudget: "Нет бюджета",
    spent: "Потрачено",
    budget: "Бюджет",
    dailyLimit: "Дневной лимит",
    daysLeft: (d) => `До конца месяца: ${d} дн.`,
    todaySpent: "Сегодня",
    setBudgetFirst: "Укажите бюджет",
    overBy: (val) => `Превышение: ${val}`,
    leftAmount: (val) => `Осталось: ${val}`,
    addExpenseBtn: "Добавить расход",
    todayExpenses: "Расходы за сегодня",
    allBtn: "Все →",
    noTodayExpenses: "Сегодня расходов пока нет 🎉",
    byCategory: "По категориям",
    doughnut: "Круговая",
    bar: "Столбчатая",
    chartEmpty: "В этом месяце пока нет расходов. Добавьте первую трату!",
    recentOps: "Последние операции",
    recordsCount: (n) => `${n} зап.`,
    emptyOps: "Список операций пуст.",
    monthlyBudgetTitle: "Месячный бюджет",
    monthlyBudgetDesc: "Укажите бюджет на месяц — дневной лимит рассчитается автоматически.",
    saveBtn: "Сохранить",
    savingBtn: "Сохранение...",
    personalAdvice: "Персональные советы",
    modalTitle: "Новый расход",
    amountLabel: "Сумма (₸)",
    chooseCategory: "Выберите категорию",
    commentLabel: "Комментарий (необязательно)",
    commentPlaceholder: "Например: Обед в столовой",
    navHome: "Главная",
    navStats: "Стат.",
    navTransfers: "Переводы",
    navAdvice: "Советы",
    transfersOutTitle: "↗️ Отправил",
    transfersInTitle: "↙️ Получил",
    addTransferOutBtn: "↗️ Отправил",
    addTransferInBtn: "↙️ Получил",
    transfersPeopleTitle: "По людям",
    peopleCount: (n) => `${n} чел.`,
    transfersHistoryTitle: "История переводов",
    filterAll: "Все",
    noTransfers: "Переводов с людьми пока нет. Загрузите PDF из Kaspi/Halyk или добавьте вручную!",
    timesCount: (n) => `${n} раз`,
    dirOutBtn: "↗️ Я отправил",
    dirInBtn: "↙️ Мне отправили",
    recipientLabelOut: "Кому отправили?",
    recipientLabelIn: "Кто отправил?",
    recipientPlaceholder: "Например: Еркебулан Т.",
    incomingAdded: "Входящий перевод записан! ↙️",
    invalidAmount: "Введите корректную сумму!",
    invalidBudget: "Введите корректную сумму бюджета!",
    expenseAdded: "Расход успешно добавлен! ✅",
    expenseDeleted: "Расход удалён 🗑",
    tapAgainToDelete: "Нажмите ещё раз для удаления",
    budgetSaved: (val) => `Бюджет сохранён: ${val} 🎯`,
    langSwitched: "Язык изменён: Русский 🇷🇺",
    serverError: "Ошибка соединения с сервером.",
    deleteTitle: "Удалить",
    pdfTitle: "Выписка Kaspi / Halyk (PDF)",
    pdfDesc: "Автоматический импорт расходов",
    pdfBtn: "Загрузить",
    pdfUploading: "Читаем...",
    pdfSuccess: (bank, added, skipped) =>
      skipped > 0
        ? `${bank}: +${added} трат (дубликатов: ${skipped}) ✅`
        : `${bank}: загружено +${added} трат ✅`,
    pdfAllDuplicates: (bank, skipped) => `${bank}: все ${skipped} записей уже добавлены`,
    months: [
      "Январь", "Февраль", "Март", "Апрель", "Май", "Июнь",
      "Июль", "Август", "Сентябрь", "Октябрь", "Ноябрь", "Декабрь",
    ],
  },
};

let currentLang = localStorage.getItem("app_lang") === "ru" ? "ru" : "kk";
let dashboardData = null;
let selectedCategory = "тамақтану";
let chartType = "doughnut";
let chartInstance = null;
let currentTab = "home";
let pendingDeleteId = null;
let pendingDeleteTimer = null;
let lastAnimatedRemaining = 0;
let selectedRecipientFilter = null;
let selectedTransferFilter = "all";
let selectedTransferDirection = "out";

function t() {
  return I18N[currentLang] || I18N.kk;
}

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

/** Revolut-style smooth counter animation */
function animateValue(el, fromVal, toVal, duration = 360) {
  if (prefersReducedMotion || fromVal === toVal) {
    el.textContent = formatTenge(toVal);
    return;
  }
  const startTime = performance.now();
  function frame(now) {
    const progress = Math.min(1, (now - startTime) / duration);
    const eased = 1 - Math.pow(1 - progress, 3);
    const current = fromVal + (toVal - fromVal) * eased;
    el.textContent = formatTenge(current);
    if (progress < 1) {
      requestAnimationFrame(frame);
    } else {
      el.textContent = formatTenge(toVal);
    }
  }
  requestAnimationFrame(frame);
}

/** Wise-style dynamic amount font scaling so digits never clip */
function updateAmountInputScale(inputEl) {
  const len = (inputEl.value || "").length;
  if (len <= 5) {
    inputEl.style.fontSize = "32px";
  } else if (len <= 7) {
    inputEl.style.fontSize = "26px";
  } else {
    inputEl.style.fontSize = "21px";
  }
}

/** Wise-style horizontal wiggle on invalid input */
function triggerWiggle(el) {
  el.classList.remove("wiggle-error");
  void el.offsetWidth;
  el.classList.add("wiggle-error");
  haptic("error");
  setTimeout(() => el.classList.remove("wiggle-error"), 450);
}

function formatDateTime(isoString) {
  if (!isoString) return "";
  const datePart = isoString.slice(0, 10);
  const timePart = isoString.slice(11, 16);
  const [, month, day] = datePart.split("-");
  const monthName = t().months[parseInt(month, 10) - 1] || month;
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

function applyStaticTexts() {
  const tr = t();
  document.documentElement.lang = currentLang;
  document.title = tr.appTitle;

  document.getElementById("lang-kk-btn").classList.toggle("active", currentLang === "kk");
  document.getElementById("lang-ru-btn").classList.toggle("active", currentLang === "ru");

  document.getElementById("loading-text").textContent = tr.loading;
  document.getElementById("header-title").textContent = tr.tabTitles[currentTab] || tr.appTitle;
  document.getElementById("label-monthly-remaining").textContent = tr.monthlyRemaining;
  document.getElementById("quick-budget-btn").textContent = tr.setupBtn;
  document.getElementById("label-spent").textContent = tr.spent;
  document.getElementById("label-budget").textContent = tr.budget;
  document.getElementById("label-daily-limit").textContent = tr.dailyLimit;
  document.getElementById("label-today-spent").textContent = tr.todaySpent;
  document.getElementById("label-add-expense-btn").textContent = tr.addExpenseBtn;
  document.getElementById("label-today-expenses").textContent = tr.todayExpenses;
  document.getElementById("go-stats-btn").textContent = tr.allBtn;

  document.getElementById("label-by-category").textContent = tr.byCategory;
  document.getElementById("chart-doughnut-btn").textContent = tr.doughnut;
  document.getElementById("chart-bar-btn").textContent = tr.bar;
  document.getElementById("chart-empty-state").textContent = tr.chartEmpty;
  document.getElementById("label-recent-ops").textContent = tr.recentOps;

  document.getElementById("label-monthly-budget-title").textContent = tr.monthlyBudgetTitle;
  document.getElementById("label-monthly-budget-desc").textContent = tr.monthlyBudgetDesc;
  document.getElementById("save-budget-btn").textContent = tr.saveBtn;
  document.getElementById("label-personal-advice").textContent = tr.personalAdvice;

  document.getElementById("label-modal-title").textContent = tr.modalTitle;
  document.getElementById("label-amount").textContent = tr.amountLabel;
  document.getElementById("label-choose-cat").textContent = tr.chooseCategory;
  document.getElementById("label-comment").textContent = tr.commentLabel;
  document.getElementById("expense-comment-input").placeholder = tr.commentPlaceholder;
  document.getElementById("submit-expense-btn").textContent = tr.saveBtn;

  document.getElementById("nav-home-label").textContent = tr.navHome;
  document.getElementById("nav-stats-label").textContent = tr.navStats;
  document.getElementById("nav-transfers-label").textContent = tr.navTransfers;
  document.getElementById("nav-advice-label").textContent = tr.navAdvice;

  document.getElementById("label-transfers-out-title").textContent = tr.transfersOutTitle;
  document.getElementById("label-transfers-in-title").textContent = tr.transfersInTitle;
  document.getElementById("open-transfer-out-btn").textContent = tr.addTransferOutBtn;
  document.getElementById("open-transfer-in-btn").textContent = tr.addTransferInBtn;
  document.getElementById("label-transfers-people").textContent = tr.transfersPeopleTitle;
  document.getElementById("label-transfers-history").textContent = tr.transfersHistoryTitle;
  document.getElementById("tr-filter-all").textContent = tr.filterAll;
  document.getElementById("transfer-dir-out-btn").textContent = tr.dirOutBtn;
  document.getElementById("transfer-dir-in-btn").textContent = tr.dirInBtn;
  document.getElementById("expense-recipient-input").placeholder = tr.recipientPlaceholder;
  updateTransferDirectionUI();

  document.getElementById("label-pdf-title").textContent = tr.pdfTitle;
  document.getElementById("label-pdf-desc").textContent = tr.pdfDesc;
  document.getElementById("pdf-upload-btn").textContent = tr.pdfBtn;
}

// ==================== API СҰРАНЫСТАРЫ ====================

async function apiRequest(path, options = {}) {
  const headers = {
    "Content-Type": "application/json",
    "ngrok-skip-browser-warning": "true",
    ...(options.headers || {}),
  };

  if (tg?.initData) {
    headers["X-Telegram-Init-Data"] = tg.initData;
  }

  const response = await fetch(path, { ...options, headers });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.detail || t().serverError);
  }
  return data;
}

async function loadDashboard() {
  try {
    showError("");
    dashboardData = await apiRequest("/api/dashboard");
    if (dashboardData.language && (dashboardData.language === "kk" || dashboardData.language === "ru")) {
      currentLang = dashboardData.language;
      localStorage.setItem("app_lang", currentLang);
    }
    document.getElementById("loading-view").classList.add("hidden");
    document.getElementById("app-content").classList.remove("hidden");
    applyStaticTexts();
    renderAll();
  } catch (err) {
    document.getElementById("loading-view").classList.add("hidden");
    showError(err.message);
  }
}

async function switchLanguage(lang) {
  if (lang !== "kk" && lang !== "ru") return;
  if (lang === currentLang && dashboardData?.language === lang) return;

  currentLang = lang;
  localStorage.setItem("app_lang", lang);
  haptic("light");
  applyStaticTexts();

  if (dashboardData) {
    renderAll();
    try {
      const res = await apiRequest("/api/language", {
        method: "PUT",
        body: JSON.stringify({ language: lang }),
      });
      dashboardData = res.dashboard;
      renderAll();
      showToast(t().langSwitched);
    } catch (err) {
      showToast(err.message);
    }
  }
}

// ==================== РЕНДЕРИНГ ====================

function renderAll() {
  if (!dashboardData) return;

  const tr = t();
  const now = new Date();
  document.getElementById("month-badge").textContent = `${tr.months[now.getMonth()]} ${now.getFullYear()}`;
  document.getElementById("greeting-text").textContent = tr.greeting(dashboardData.user.first_name);

  renderHome();
  renderStats();
  renderTransfers();
  renderAdvice();
  renderModalCategories();
}

function renderHome() {
  const m = dashboardData.metrics;
  const tr = t();

  const remEl = document.getElementById("remaining-budget-value");
  if (m.monthly_budget > 0) {
    animateValue(remEl, lastAnimatedRemaining, m.remaining_budget);
    lastAnimatedRemaining = m.remaining_budget;
  } else {
    remEl.textContent = tr.noBudget;
    lastAnimatedRemaining = 0;
  }

  document.getElementById("month-spent-value").textContent = formatTenge(m.month_spent);
  document.getElementById("month-budget-value").textContent = formatTenge(m.monthly_budget);

  const monthBar = document.getElementById("month-progress-bar");
  monthBar.style.width = `${Math.min(100, m.month_progress)}%`;
  monthBar.className = `h-full rounded-full transition-all duration-500 ${
    m.is_over_monthly ? "bg-red-300" : m.month_progress >= 80 ? "bg-amber-300" : "bg-white"
  }`;

  // Күнделікті лимит
  document.getElementById("days-left-text").textContent = tr.daysLeft(m.days_left);
  document.getElementById("daily-limit-badge").textContent =
    m.monthly_budget > 0 ? formatTenge(m.daily_limit) : "—";
  document.getElementById("today-spent-value").textContent = formatTenge(m.today_spent);

  const dailyBar = document.getElementById("daily-progress-bar");
  dailyBar.style.width = `${Math.min(100, m.daily_progress)}%`;

  const todayRemEl = document.getElementById("today-remaining-text");
  if (m.monthly_budget <= 0) {
    dailyBar.className = "h-full rounded-full transition-all duration-500 bg-slate-400";
    todayRemEl.textContent = tr.setBudgetFirst;
    todayRemEl.className = "font-semibold text-hint whitespace-nowrap shrink-0";
  } else if (m.is_over_daily) {
    dailyBar.className = "h-full rounded-full transition-all duration-500 bg-red-500";
    todayRemEl.textContent = tr.overBy(formatTenge(Math.abs(m.today_remaining)));
    todayRemEl.className = "font-bold text-red-500 whitespace-nowrap shrink-0";
  } else if (m.daily_progress >= 80) {
    dailyBar.className = "h-full rounded-full transition-all duration-500 bg-amber-500";
    todayRemEl.textContent = tr.leftAmount(formatTenge(m.today_remaining));
    todayRemEl.className = "font-bold text-amber-500 whitespace-nowrap shrink-0";
  } else {
    dailyBar.className = "h-full rounded-full transition-all duration-500 bg-emerald-500";
    todayRemEl.textContent = tr.leftAmount(formatTenge(m.today_remaining));
    todayRemEl.className = "font-bold text-emerald-500 whitespace-nowrap shrink-0";
  }

  // Бүгінгі шығындар
  const todayList = document.getElementById("today-expenses-list");
  if (!dashboardData.today_expenses.length) {
    todayList.innerHTML = `<p class="text-xs text-hint text-center py-5">${tr.noTodayExpenses}</p>`;
    return;
  }

  todayList.innerHTML = dashboardData.today_expenses
    .slice(0, 6)
    .map(
      (item) => `
      <div class="flex items-center justify-between gap-2 py-2.5 border-b last:border-b-0" style="border-color: var(--border-color);">
        <div class="flex items-center gap-3 min-w-0 flex-1">
          <div class="w-10 h-10 rounded-xl flex items-center justify-center text-lg shrink-0" style="background-color: ${item.category_color}22;">
            ${item.category_icon}
          </div>
          <div class="min-w-0 flex-1">
            <div class="text-sm font-semibold truncate">${escapeHtml(item.category_name)}</div>
            <div class="text-xs text-hint truncate">${
              item.comment ? escapeHtml(item.comment) : item.created_at.slice(11, 16)
            }</div>
          </div>
        </div>
        <div class="text-sm font-bold tabular-nums whitespace-nowrap shrink-0">-${formatTenge(item.amount)}</div>
      </div>
    `
    )
    .join("");
}

function renderStats() {
  const stats = dashboardData.category_stats;
  const recent = dashboardData.recent_expenses;
  const tr = t();

  document.getElementById("recent-count-badge").textContent = tr.recordsCount(recent.length);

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
      <div class="space-y-1">
        <div class="flex items-center justify-between gap-2 text-xs">
          <div class="flex items-center gap-2 min-w-0">
            <span class="w-2.5 h-2.5 rounded-full shrink-0" style="background-color: ${cat.color};"></span>
            <span class="font-semibold truncate">${cat.icon} ${escapeHtml(cat.name)}</span>
          </div>
          <div class="font-bold tabular-nums whitespace-nowrap shrink-0">
            ${formatTenge(cat.total)} <span class="text-hint font-normal">(${cat.percent}%)</span>
          </div>
        </div>
        <div class="w-full h-1.5 rounded-full overflow-hidden" style="background-color: var(--bg-color);">
          <div class="h-full rounded-full transition-all duration-500" style="width: ${Math.min(100, cat.percent)}%; background-color: ${cat.color};"></div>
        </div>
      </div>
    `
    )
    .join("");

  // Соңғы операциялар тізімі (2-tap inline delete without browser confirm popup)
  const recentEl = document.getElementById("recent-expenses-list");
  if (!recent.length) {
    recentEl.innerHTML = `<p class="text-xs text-hint text-center py-5">${tr.emptyOps}</p>`;
    return;
  }

  recentEl.innerHTML = recent
    .map((item) => {
      const isArmed = pendingDeleteId === item.id;
      return `
      <div class="flex items-center justify-between gap-2 py-2.5 border-b last:border-b-0" style="border-color: var(--border-color);">
        <div class="flex items-center gap-3 min-w-0 flex-1">
          <div class="w-10 h-10 rounded-xl flex items-center justify-center text-lg shrink-0" style="background-color: ${item.category_color}22;">
            ${item.category_icon}
          </div>
          <div class="min-w-0 flex-1">
            <div class="text-sm font-semibold truncate">${escapeHtml(item.category_name)}</div>
            <div class="text-xs text-hint truncate">
              ${item.comment ? `${escapeHtml(item.comment)} • ` : ""}${formatDateTime(item.created_at)}
            </div>
          </div>
        </div>
        <div class="flex items-center gap-2 shrink-0">
          <span class="text-sm font-bold tabular-nums whitespace-nowrap">-${formatTenge(item.amount)}</span>
          <button
            type="button"
            class="delete-expense-btn h-8 ${isArmed ? "px-2.5 bg-red-500 text-white" : "w-8 text-red-500 bg-red-500/10"} rounded-xl flex items-center justify-center text-xs font-bold active:scale-90 transition-all shrink-0"
            data-id="${item.id}"
            title="${tr.deleteTitle}"
          >${isArmed ? "✓" : "🗑"}</button>
        </div>
      </div>
    `;
    })
    .join("");

  recentEl.querySelectorAll(".delete-expense-btn").forEach((btn) => {
    btn.addEventListener("click", () => handleDeleteExpense(Number(btn.dataset.id)));
  });
}

function renderChart() {
  const stats = dashboardData?.category_stats || [];
  if (!stats.length) return;

  const ctx = document.getElementById("expenses-chart").getContext("2d");
  const hintColor = getComputedStyle(document.documentElement).getPropertyValue("--hint-color").trim() || "#64748b";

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
          data: values,
          backgroundColor: colors,
          borderWidth: chartType === "doughnut" ? 2 : 0,
          borderRadius: chartType === "bar" ? 8 : 0,
          maxBarThickness: 36,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      animation: { duration: prefersReducedMotion ? 0 : 420 },
      plugins: {
        legend: { display: false },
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
                ticks: { color: hintColor, font: { size: 10 }, maxRotation: 0, autoSkip: false },
                grid: { display: false },
              },
              y: {
                ticks: { color: hintColor, font: { size: 10 } },
                grid: { color: "rgba(148, 163, 184, 0.15)" },
              },
            }
          : undefined,
      cutout: chartType === "doughnut" ? "66%" : undefined,
    },
  });
}

function formatFullDate(isoString) {
  if (!isoString || isoString.length < 10) return "";
  const [y, m, d] = isoString.slice(0, 10).split("-");
  return `${d}.${m}.${y}`;
}

function getInitials(name) {
  const parts = (name || "").trim().split(/\s+/).filter(Boolean);
  if (!parts.length) return "👤";
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return (parts[0][0] + parts[1][0]).toUpperCase();
}

function renderTransfers() {
  const tr = t();
  const data = dashboardData.transfers || {
    total_outgoing: 0,
    total_incoming: 0,
    net_balance: 0,
    by_recipient: [],
    history: [],
  };

  document.getElementById("transfers-outgoing-value").textContent = formatTenge(data.total_outgoing ?? data.total_transferred ?? 0);
  document.getElementById("transfers-incoming-value").textContent = `+${formatTenge(data.total_incoming || 0)}`;
  document.getElementById("transfers-people-count").textContent = tr.peopleCount(data.by_recipient.length);

  const peopleEl = document.getElementById("transfers-people-list");
  if (!data.by_recipient.length) {
    peopleEl.innerHTML = `<p class="text-xs text-hint text-center py-5 leading-relaxed">${tr.noTransfers}</p>`;
  } else {
    peopleEl.innerHTML = data.by_recipient
      .map((person) => {
        const isSelected = selectedRecipientFilter === person.recipient;
        const outAmt = person.outgoing ?? person.total ?? 0;
        const inAmt = person.incoming ?? 0;
        const net = person.net ?? (inAmt - outAmt);
        const netStr = net > 0 ? `+${formatTenge(net)}` : net < 0 ? `-${formatTenge(Math.abs(net))}` : "0 ₸";
        const netClass = net > 0 ? "text-emerald-500" : net < 0 ? "text-rose-500" : "text-hint";
        return `
        <button
          type="button"
          class="recipient-row w-full text-left flex items-center justify-between gap-2 py-2.5 px-2 -mx-2 rounded-xl transition ${
            isSelected ? "bg-cyan-500/15" : "hover:bg-slate-500/5"
          } border-b last:border-b-0"
          style="border-color: var(--border-color);"
          data-recipient="${escapeHtml(person.recipient)}"
        >
          <div class="flex items-center gap-3 min-w-0 flex-1">
            <div class="w-10 h-10 rounded-full flex items-center justify-center text-xs font-extrabold shrink-0 bg-cyan-500/20 text-cyan-600 dark:text-cyan-400">
              ${escapeHtml(getInitials(person.recipient))}
            </div>
            <div class="min-w-0 flex-1">
              <div class="text-sm font-bold truncate">${escapeHtml(person.recipient)}</div>
              <div class="text-[11px] text-hint truncate tabular-nums">↗ ${formatTenge(outAmt)} • ↙ ${formatTenge(inAmt)}</div>
            </div>
          </div>
          <div class="text-right shrink-0">
            <div class="text-sm font-extrabold tabular-nums whitespace-nowrap ${netClass}">${netStr}</div>
            <div class="text-[10px] text-hint whitespace-nowrap">${tr.timesCount(person.count)}</div>
          </div>
        </button>
      `;
      })
      .join("");

    peopleEl.querySelectorAll(".recipient-row").forEach((btn) => {
      btn.addEventListener("click", () => {
        const name = btn.dataset.recipient;
        selectedRecipientFilter = selectedRecipientFilter === name ? null : name;
        haptic("light");
        renderTransfers();
      });
    });
  }

  // Update direction filter buttons
  [
    ["all", "tr-filter-all"],
    ["out", "tr-filter-out"],
    ["in", "tr-filter-in"],
  ].forEach(([mode, id]) => {
    const btn = document.getElementById(id);
    if (!btn) return;
    btn.className =
      selectedTransferFilter === mode
        ? "px-2 py-1 rounded-lg btn-primary whitespace-nowrap"
        : "px-2 py-1 rounded-lg text-hint whitespace-nowrap";
  });

  const clearBtn = document.getElementById("clear-recipient-filter-btn");
  clearBtn.classList.toggle("hidden", !selectedRecipientFilter);

  const filteredHistory = data.history.filter((item) => {
    if (selectedRecipientFilter && item.recipient !== selectedRecipientFilter) return false;
    const dir = item.direction === "in" ? "in" : "out";
    if (selectedTransferFilter !== "all" && dir !== selectedTransferFilter) return false;
    return true;
  });

  const historyEl = document.getElementById("transfers-history-list");
  if (!filteredHistory.length) {
    historyEl.innerHTML = `<p class="text-xs text-hint text-center py-5">${tr.emptyOps}</p>`;
    return;
  }

  historyEl.innerHTML = filteredHistory
    .map((item) => {
      const isArmed = pendingDeleteId === item.id;
      const isIncoming = item.direction === "in";
      const iconBg = isIncoming ? "bg-emerald-500/15" : "bg-cyan-500/15";
      const arrow = isIncoming ? "↙️" : "↗️";
      const amountText = isIncoming ? `+${formatTenge(item.amount)}` : `-${formatTenge(item.amount)}`;
      const amountClass = isIncoming ? "text-emerald-500" : "";
      return `
      <div class="flex items-center justify-between gap-2 py-2.5 border-b last:border-b-0" style="border-color: var(--border-color);">
        <div class="flex items-center gap-3 min-w-0 flex-1">
          <div class="w-9 h-9 rounded-xl flex items-center justify-center text-base shrink-0 ${iconBg}">${arrow}</div>
          <div class="min-w-0 flex-1">
            <div class="text-sm font-semibold truncate">${escapeHtml(item.recipient)}</div>
            <div class="text-xs text-hint truncate">${formatFullDate(item.created_at)}</div>
          </div>
        </div>
        <div class="flex items-center gap-2 shrink-0">
          <span class="text-sm font-bold tabular-nums whitespace-nowrap ${amountClass}">${amountText}</span>
          <button
            type="button"
            class="delete-transfer-btn h-8 ${isArmed ? "px-2.5 bg-red-500 text-white" : "w-8 text-red-500 bg-red-500/10"} rounded-xl flex items-center justify-center text-xs font-bold active:scale-90 transition-all shrink-0"
            data-id="${item.id}"
            title="${tr.deleteTitle}"
          >${isArmed ? "✓" : "🗑"}</button>
        </div>
      </div>
    `;
    })
    .join("");

  historyEl.querySelectorAll(".delete-transfer-btn").forEach((btn) => {
    btn.addEventListener("click", () => handleDeleteExpense(Number(btn.dataset.id)));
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
          <div class="text-xs font-bold mb-1 leading-snug">${icon} ${escapeHtml(tip.title)}</div>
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
        class="cat-tile ${cat.key === selectedCategory ? "selected" : ""} px-2 py-2 rounded-2xl flex flex-col items-center justify-center gap-1"
        data-category="${cat.key}"
      >
        <span class="text-2xl leading-none">${cat.icon}</span>
        <span class="text-[11px] font-bold truncate w-full text-center">${escapeHtml(cat.name)}</span>
      </button>
    `
    )
    .join("");

  grid.querySelectorAll(".cat-tile").forEach((btn) => {
    btn.addEventListener("click", () => {
      selectedCategory = btn.dataset.category;
      haptic("light");
      toggleRecipientField();
      renderModalCategories();
    });
  });
  toggleRecipientField();
}

function toggleRecipientField() {
  const wrapper = document.getElementById("recipient-field-wrapper");
  if (wrapper) {
    wrapper.classList.toggle("hidden", selectedCategory !== "аударымдар");
  }
  updateTransferDirectionUI();
}

function updateTransferDirectionUI() {
  const tr = t();
  const outBtn = document.getElementById("transfer-dir-out-btn");
  const inBtn = document.getElementById("transfer-dir-in-btn");
  const label = document.getElementById("label-recipient");
  if (!outBtn || !inBtn || !label) return;

  if (selectedTransferDirection === "in") {
    outBtn.className = "py-2 rounded-lg text-xs font-bold text-hint whitespace-nowrap truncate";
    inBtn.className = "py-2 rounded-lg text-xs font-bold bg-emerald-500 text-white whitespace-nowrap truncate";
    label.textContent = tr.recipientLabelIn;
  } else {
    outBtn.className = "py-2 rounded-lg text-xs font-bold btn-primary whitespace-nowrap truncate";
    inBtn.className = "py-2 rounded-lg text-xs font-bold text-hint whitespace-nowrap truncate";
    label.textContent = tr.recipientLabelOut;
  }
}

// ==================== ОҚИҒАЛАР ЖӘНЕ ӘРЕКЕТТЕР ====================

function switchTab(tabName) {
  currentTab = tabName;
  pendingDeleteId = null;
  haptic("light");

  ["home", "stats", "transfers", "advice"].forEach((tab) => {
    const el = document.getElementById(`tab-${tab}`);
    const isActive = tab === tabName;
    el.classList.toggle("hidden", !isActive);
    if (isActive) {
      el.classList.remove("tab-enter");
      void el.offsetWidth;
      el.classList.add("tab-enter");
    }
  });

  document.querySelectorAll(".nav-item").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.tab === tabName);
  });

  document.getElementById("header-title").textContent = t().tabTitles[tabName] || t().appTitle;
  window.scrollTo({ top: 0, behavior: prefersReducedMotion ? "auto" : "smooth" });

  if (tabName === "stats" && dashboardData?.category_stats?.length) {
    setTimeout(renderChart, 40);
  }
}

function openAddModal(presetCategory = null, presetDirection = "out") {
  haptic("light");
  if (presetCategory) {
    selectedCategory = presetCategory;
    if (dashboardData) renderModalCategories();
  }
  selectedTransferDirection = presetDirection === "in" ? "in" : "out";
  toggleRecipientField();
  document.getElementById("add-expense-modal").classList.remove("hidden");
  document.body.style.overflow = "hidden";
  const amountInput = document.getElementById("expense-amount-input");
  amountInput.value = "";
  updateAmountInputScale(amountInput);
  document.getElementById("expense-comment-input").value = "";
  document.getElementById("expense-recipient-input").value = "";
  setTimeout(() => amountInput.focus(), 120);
}

function closeAddModal() {
  document.getElementById("add-expense-modal").classList.add("hidden");
  document.body.style.overflow = "";
}

async function handleAddExpense(event) {
  event.preventDefault();
  const amountInput = document.getElementById("expense-amount-input");
  const commentInput = document.getElementById("expense-comment-input");
  const recipientInput = document.getElementById("expense-recipient-input");
  const submitBtn = document.getElementById("submit-expense-btn");
  const tr = t();

  const amount = parseFloat(amountInput.value);
  if (!amount || amount <= 0) {
    triggerWiggle(amountInput);
    showToast(tr.invalidAmount);
    return;
  }

  const recipient = selectedCategory === "аударымдар" ? recipientInput.value.trim() : "";
  const direction = selectedCategory === "аударымдар" ? selectedTransferDirection : "out";

  submitBtn.disabled = true;
  submitBtn.textContent = tr.savingBtn;

  try {
    const res = await apiRequest("/api/expenses", {
      method: "POST",
      body: JSON.stringify({
        category: selectedCategory,
        amount,
        comment: commentInput.value.trim() || recipient,
        recipient,
        direction,
      }),
    });
    dashboardData = res.dashboard;
    renderAll();
    closeAddModal();
    haptic("success");
    showToast(direction === "in" ? tr.incomingAdded : tr.expenseAdded);
  } catch (err) {
    haptic("error");
    showToast(err.message);
  } finally {
    submitBtn.disabled = false;
    submitBtn.textContent = tr.saveBtn;
  }
}

async function handleDeleteExpense(expenseId) {
  const tr = t();

  // 2-tap inline confirmation (Cash App / Open UI non-blocking pattern)
  if (pendingDeleteId !== expenseId) {
    pendingDeleteId = expenseId;
    haptic("light");
    renderStats();
    renderTransfers();
    showToast(tr.tapAgainToDelete);
    clearTimeout(pendingDeleteTimer);
    pendingDeleteTimer = setTimeout(() => {
      pendingDeleteId = null;
      if (dashboardData) {
        renderStats();
        renderTransfers();
      }
    }, 3000);
    return;
  }

  clearTimeout(pendingDeleteTimer);
  pendingDeleteId = null;

  try {
    const res = await apiRequest(`/api/expenses/${expenseId}`, {
      method: "DELETE",
    });
    dashboardData = res.dashboard;
    renderAll();
    haptic("success");
    showToast(tr.expenseDeleted);
  } catch (err) {
    haptic("error");
    showToast(err.message);
  }
}

async function handleSaveBudget(amountOverride = null) {
  const input = document.getElementById("budget-input");
  const amount = amountOverride !== null ? amountOverride : parseFloat(input.value);
  const tr = t();

  if (!amount || amount <= 0) {
    triggerWiggle(input);
    showToast(tr.invalidBudget);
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
    showToast(tr.budgetSaved(formatTenge(amount)));
  } catch (err) {
    haptic("error");
    showToast(err.message);
  }
}

async function handlePdfUpload(event) {
  const input = event.target;
  const file = input.files?.[0];
  if (!file) return;

  const btn = document.getElementById("pdf-upload-btn");
  const tr = t();
  btn.textContent = tr.pdfUploading;
  btn.style.pointerEvents = "none";

  try {
    const formData = new FormData();
    formData.append("file", file);

    const headers = { "ngrok-skip-browser-warning": "true" };
    if (tg?.initData) {
      headers["X-Telegram-Init-Data"] = tg.initData;
    }

    const response = await fetch("/api/import-pdf", {
      method: "POST",
      headers,
      body: formData,
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      throw new Error(data.detail || tr.serverError);
    }

    dashboardData = data.dashboard;
    renderAll();
    haptic("success");

    if (data.imported_count > 0) {
      showToast(tr.pdfSuccess(data.bank_name, data.imported_count, data.skipped_count));
    } else {
      showToast(tr.pdfAllDuplicates(data.bank_name, data.skipped_count));
    }
  } catch (err) {
    haptic("error");
    showToast(err.message);
  } finally {
    input.value = "";
    btn.textContent = t().pdfBtn;
    btn.style.pointerEvents = "";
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

  applyStaticTexts();

  // Тіл ауыстырғыш
  document.getElementById("lang-kk-btn").addEventListener("click", () => switchLanguage("kk"));
  document.getElementById("lang-ru-btn").addEventListener("click", () => switchLanguage("ru"));

  // Навигация
  document.querySelectorAll(".nav-item").forEach((btn) => {
    btn.addEventListener("click", () => switchTab(btn.dataset.tab));
  });

  document.getElementById("quick-budget-btn").addEventListener("click", () => switchTab("advice"));
  document.getElementById("go-stats-btn").addEventListener("click", () => switchTab("stats"));

  // Модалды терезе
  document.getElementById("open-add-modal-btn").addEventListener("click", () => openAddModal());
  document.getElementById("open-transfer-out-btn").addEventListener("click", () => openAddModal("аударымдар", "out"));
  document.getElementById("open-transfer-in-btn").addEventListener("click", () => openAddModal("аударымдар", "in"));
  document.getElementById("transfer-dir-out-btn").addEventListener("click", () => {
    selectedTransferDirection = "out";
    haptic("light");
    updateTransferDirectionUI();
  });
  document.getElementById("transfer-dir-in-btn").addEventListener("click", () => {
    selectedTransferDirection = "in";
    haptic("light");
    updateTransferDirectionUI();
  });
  [
    ["all", "tr-filter-all"],
    ["out", "tr-filter-out"],
    ["in", "tr-filter-in"],
  ].forEach(([mode, id]) => {
    document.getElementById(id).addEventListener("click", () => {
      selectedTransferFilter = mode;
      haptic("light");
      renderTransfers();
    });
  });
  document.getElementById("clear-recipient-filter-btn").addEventListener("click", () => {
    selectedRecipientFilter = null;
    haptic("light");
    renderTransfers();
  });
  document.getElementById("close-add-modal-btn").addEventListener("click", closeAddModal);
  document.getElementById("add-expense-modal").addEventListener("click", (e) => {
    if (e.target.id === "add-expense-modal") closeAddModal();
  });
  document.getElementById("add-expense-form").addEventListener("submit", handleAddExpense);

  const amountInput = document.getElementById("expense-amount-input");
  amountInput.addEventListener("input", () => updateAmountInputScale(amountInput));

  document.querySelectorAll(".quick-amt-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      amountInput.value = btn.dataset.amount;
      updateAmountInputScale(amountInput);
      haptic("light");
    });
  });

  // Диаграмма түрін ауыстыру
  const doughnutBtn = document.getElementById("chart-doughnut-btn");
  const barBtn = document.getElementById("chart-bar-btn");

  doughnutBtn.addEventListener("click", () => {
    chartType = "doughnut";
    doughnutBtn.className = "px-2.5 py-1 rounded-lg btn-primary whitespace-nowrap";
    barBtn.className = "px-2.5 py-1 rounded-lg text-hint whitespace-nowrap";
    haptic("light");
    renderChart();
  });

  barBtn.addEventListener("click", () => {
    chartType = "bar";
    barBtn.className = "px-2.5 py-1 rounded-lg btn-primary whitespace-nowrap";
    doughnutBtn.className = "px-2.5 py-1 rounded-lg text-hint whitespace-nowrap";
    haptic("light");
    renderChart();
  });

  // Бюджет баптау
  document.getElementById("save-budget-btn").addEventListener("click", () => handleSaveBudget());
  document.querySelectorAll(".budget-preset-btn").forEach((btn) => {
    btn.addEventListener("click", () => handleSaveBudget(Number(btn.dataset.amount)));
  });

  // PDF үзінді импорттау
  document.getElementById("pdf-upload-input").addEventListener("change", handlePdfUpload);

  loadDashboard();
}

document.addEventListener("DOMContentLoaded", initApp);
