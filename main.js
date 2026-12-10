/* ═══════════════════════════════════════════════════════════════
   NOVA CINEMA — Front-end engine (vanilla JS, no build step)
   Developer: Nova AI
   ═══════════════════════════════════════════════════════════════ */
(function () {
  "use strict";

  /* ---------------------------------------------------------------
     Constants & helpers
  --------------------------------------------------------------- */
  const API = "/api/index";
  const MYSEED = {
    async search(type, q) {
      const url = `${API}?route=myseed-search&type=${encodeURIComponent(type||"movie")}&q=${encodeURIComponent(q||"")}`;
      const r = await fetch(url, { headers: { "Accept": "application/json" } });
      if (!r.ok) throw new Error("myseed search failed");
      return r.json();
    },
    async resolve(u) {
      const url = `${API}?route=myseed-resolve&url=${encodeURIComponent(u||"")}`;
      const r = await fetch(url, { headers: { "Accept": "application/json" } });
      if (!r.ok) throw new Error("myseed resolve failed");
      return r.json();
    }
  };
  const FALLBACK_POSTER = "/assets/img/no-poster.svg";
  const LS = {
    list: "nova.list.v1",
    progress: "nova.progress.v1",
    recent: "nova.recent.v1",
    lang: "nova.lang.v1",
    accent: "nova.accent.v1",
    theme: "ses.tv.theme.v1",
  };

  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));
  const icon = (name, cls = "ico") =>
    `<svg class="${cls}" aria-hidden="true"><use href="#i-${name}"/></svg>`;
  const esc = (value) =>
    String(value == null ? "" : value).replace(/[&<>"']/g, (ch) => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
    }[ch]));
  const clamp = (v, min, max) => Math.min(max, Math.max(min, v));
  const isSeries = (item) => item && item.type === "series";
  const isDemo = (item) => !!(item && item.demo);

  const store = {
    get(key, fallback) {
      try {
        const raw = localStorage.getItem(key);
        return raw ? JSON.parse(raw) : fallback;
      } catch { return fallback; }
    },
    set(key, value) {
      try { localStorage.setItem(key, JSON.stringify(value)); } catch { /* ignore */ }
    },
  };

  const state = {
    home: null,
    lang: store.get(LS.lang, "ar"),
    accent: "mono",
    theme: store.get(LS.theme, "dark"),
    nav: "home",
    hero: { items: [], index: 0, timer: null },
    registry: new Map(),
    filters: { type: "all", category: "", sort: "latest" },
    grid: { page: 0, hasMore: true, loading: false, items: [], total: 0, seeded: false },
    search: { query: "", ctrl: null, timer: null, results: [], server: [], local: [], mode: "all", focus: -1, degraded: false, cache: new Map() },
    detail: { item: null, seasons: [], episodes: [], activeSeason: 0 },
    player: { item: null, realid: "", url: "", hls: null, plyr: null, saveAt: 0 },
    list: store.get(LS.list, []),
    progress: store.get(LS.progress, []),
    recent: store.get(LS.recent, []),
  };

  document.documentElement.dataset.theme = state.theme === "light" ? "light" : "dark";
  function setTheme(theme) {
    state.theme = theme === "light" ? "light" : "dark";
    document.documentElement.dataset.theme = state.theme;
    store.set(LS.theme, state.theme);
    const meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.content = state.theme === "light" ? "#f5f5f7" : "#050505";
    $$(".theme-choice").forEach((b) => { const active = b.dataset.themeChoice === state.theme; b.classList.toggle("is-selected", active); b.setAttribute("aria-pressed", String(active)); });
  }
  function openSettings() { const el = $("#settingsOverlay"); el.hidden = false; requestAnimationFrame(() => el.classList.add("is-open")); setTheme(state.theme); }
  function closeSettings() { const el = $("#settingsOverlay"); el.classList.remove("is-open"); setTimeout(() => { el.hidden = true; }, 180); }

  /* ---------------------------------------------------------------
     i18n
  --------------------------------------------------------------- */
  const I18N = {
    ar: {
      "nav.home": "الرئيسية", "nav.movies": "أفلام", "nav.series": "مسلسلات",
      "nav.browse": "تصفّح", "nav.list": "قائمتي",
      "search.short": "بحث", "search.placeholder": "ابحث عن فيلم، مسلسل، أو نجم…",
      "search.recent": "عمليات بحث حديثة", "search.clearRecent": "مسح",
      "search.trending": "الأكثر بحثاً الآن", "search.close": "إغلاق",
      "search.open": "فتح النتيجة", "search.no": "لا شيء يطابق بحثك",
      "search.noText": "جرّب اسم الفيلم بالإنجليزية أو كلمة أقصر.",
      "hero.eyebrow": "عرض نوفا الأول", "hero.fc": "متوفر الآن",
      "btn.watch": "مشاهدة الآن", "btn.details": "التفاصيل", "btn.list": "قائمتي",
      "btn.more": "تحميل المزيد", "btn.retry": "إعادة المحاولة",
      "top.kicker": "الأعلى هذا الأسبوع", "top.title": "TOP 10",
      "browse.kicker": "مكتبة نوفا",
      "filter.all": "الكل", "filter.movies": "أفلام", "filter.series": "مسلسلات",
      "sort.latest": "الأحدث", "sort.rating": "الأعلى تقييماً",
      "sort.year": "سنة الإصدار", "sort.title": "أبجدياً",
      "status.live": "مباشر", "loading.more": "جارٍ تحميل المزيد…",
      "empty.title": "لا توجد نتائج", "empty.text": "جرّب كلمة بحث أخرى أو غيّر التصنيف.",
      "end.text": "وصلت إلى نهاية المكتبة — استمتع بالعرض",
      "list.kicker": "محفوظاتك", "list.title": "قائمتي", "list.clear": "إفراغ القائمة",
      "list.continue": "متابعة المشاهدة", "list.emptyTitle": "قائمتك فارغة",
      "list.emptyText": "اضغط علامة الحفظ على أي فيلم أو مسلسل ليظهر هنا.",
      "list.discover": "اكتشف الآن",
      "promise.1t": "مختارات بذوق سينمائي",
      "promise.1d": "مكتبة تُحدَّث يومياً بأحدث الأفلام والمسلسلات من كل أنحاء العالم.",
      "promise.2t": "مشغل سينمائي فاخر",
      "promise.2d": "جودة عالية، تشغيل سلس على كل الأجهزة، ودعم كامل للشاشات الكبيرة.",
      "promise.3t": "قائمتك تنتظرك",
      "promise.3d": "احفظ أعمالك المفضلة وتابع من حيث توقفت، على أي جهاز.",
      "promise.4t": "تجربة عربية عالمية",
      "promise.4d": "واجهة عربية أنيقة بمعايير عالمية، مع إمكانية التبديل للإنجليزية.",
      "footer.tagline": "أساطير الشاشة، بين يديك. تجربة سينمائية عربية بمعايير عالمية.",
      "footer.site": "الموقع", "footer.help": "المساعدة", "footer.about": "عن نوفا سينما",
      "footer.faq": "الأسئلة الشائعة", "footer.contact": "تواصل معنا",
      "footer.dmca": "حقوق الملكية", "footer.note": "ملاحظة",
      "footer.disclaimer": "نوفا سينما واجهة عرض فقط ولا تستضيف أي محتوى على خوادمها؛ جميع المواد تأتي من مصادرها الأصلية.",
      "footer.made": "صُنع بشغف بواسطة Nova AI", "footer.rights": "جميع الحقوق محفوظة",
      "footer.built": "تجربة سينمائية",
      "detail.seasons": "المواسم", "detail.episodes": "الحلقات",
      "detail.playFirst": "شاهد أول حلقة",
      "player.now": "الآن يُعرض", "player.loading": "جارٍ تجهيز السيرفر…",
      "player.errTitle": "تعذّر تشغيل السيرفر",
      "player.errText": "جرّب مرة أخرى، أو اختر عملاً آخر — قد يكون المصدر غير متاح مؤقتاً.",
      "player.note": "المصدر خارجي · قد يتغيّر الرابط تلقائياً",
      "player.volumeLevel": "مستوى الصوت",
      "row.latest": "أحدث الإضافات", "row.latestSub": "طازج من السينما",
      "row.movies": "أفلام مختارة", "row.moviesSub": "سينما بلا حدود",
      "row.series": "مسلسلات تستحق المتابعة", "row.seriesSub": "حلقات وحكايات",
      "row.ramadan": "دراما رمضان", "row.ramadanSub": "أجواء الشهر الكريم",
      "row.anime": "عالم الأنمي", "row.animeSub": "لكل عاشق للخيال",
      "row.top": "اختيارات المحررين", "row.topSub": "تحف سينمائية لا تفوّت",
      "meta.movie": "فيلم", "meta.series": "مسلسل",
      "count.items": "عملاً", "count.results": "نتيجة",
      "toast.added": "أُضيف إلى قائمتك", "toast.removed": "أُزيل من قائمتك",
      "toast.copied": "تم نسخ الرابط", "toast.copyFail": "تعذّر النسخ",
      "toast.demo": "وضع العرض التجريبي — المصدر غير متاح حالياً",
      "toast.accent": "لوحة ألوان جديدة: ", "toast.share": "تم تجهيز رابط المشاركة",
      "toast.listEmpty": "قائمتك فارغة بالفعل",
      "toast.loadFail": "تعذّر تحميل المحتوى — تحقق من الاتصال",
      "toast.episodeFail": "تعذّر تحميل الحلقات",
      "player.copy": "نسخ الرابط",
      "acc.gold": "ذهبي سينمائي", "acc.royal": "بنفسجي ملكي",
      "acc.ember": "جمري", "acc.ice": "جليدي",
      "age.all": "كل الأعمار",
    },
    en: {
      "nav.home": "Home", "nav.movies": "Movies", "nav.series": "Series",
      "nav.browse": "Browse", "nav.list": "My List",
      "search.short": "Search", "search.placeholder": "Search a movie, series or star…",
      "search.recent": "Recent searches", "search.clearRecent": "Clear",
      "search.trending": "Trending now", "search.close": "Close",
      "search.open": "Open result", "search.no": "Nothing matches",
      "search.noText": "Try the original English title or a shorter word.",
      "hero.eyebrow": "NOVA PREMIERE", "hero.fc": "Now available",
      "btn.watch": "Watch now", "btn.details": "Details", "btn.list": "My list",
      "btn.more": "Load more", "btn.retry": "Try again",
      "top.kicker": "Top this week", "top.title": "TOP 10",
      "browse.kicker": "NOVA LIBRARY",
      "filter.all": "All", "filter.movies": "Movies", "filter.series": "Series",
      "sort.latest": "Latest", "sort.rating": "Top rated",
      "sort.year": "Release year", "sort.title": "A–Z",
      "status.live": "Live", "loading.more": "Loading more…",
      "empty.title": "No results", "empty.text": "Try another search or category.",
      "end.text": "You have reached the end — enjoy the show",
      "list.kicker": "SAVED", "list.title": "My List", "list.clear": "Clear list",
      "list.continue": "Continue watching", "list.emptyTitle": "Your list is empty",
      "list.emptyText": "Tap the save icon on any title to keep it here.",
      "list.discover": "Discover now",
      "promise.1t": "Curated with taste", "promise.1d": "A library refreshed daily with the latest titles from around the world.",
      "promise.2t": "A cinema-grade player", "promise.2d": "High quality, smooth playback everywhere, full big-screen support.",
      "promise.3t": "Your list awaits", "promise.3d": "Save favourites and resume exactly where you stopped.",
      "promise.4t": "Arabic, built for the world", "promise.4d": "Elegant Arabic RTL design with instant English switching.",
      "footer.tagline": "Where legends stream. Arabic cinema experience, world-class standards.",
      "footer.site": "Site", "footer.help": "Help", "footer.about": "About NOVA",
      "footer.faq": "FAQ", "footer.contact": "Contact", "footer.dmca": "Copyright",
      "footer.note": "Note",
      "footer.disclaimer": "NOVA CINEMA is a discovery interface only. We do not host any content; all media comes from its original sources.",
      "footer.made": "Crafted with passion by Nova AI", "footer.rights": "All rights reserved",
      "footer.built": "A cinema experience",
      "detail.seasons": "Seasons", "detail.episodes": "Episodes",
      "detail.playFirst": "Play first episode",
      "player.now": "Now playing", "player.loading": "Preparing the stream…",
      "player.errTitle": "This source failed to play",
      "player.errText": "Try again or pick another title — the source may be temporarily offline.",
      "player.note": "External source · the link may rotate",
      "player.volumeLevel": "Volume level",
      "row.latest": "Recently added", "row.latestSub": "Fresh from the cinema",
      "row.movies": "Featured movies", "row.moviesSub": "Cinema without limits",
      "row.series": "Series worth bingeing", "row.seriesSub": "Episodes & stories",
      "row.ramadan": "Ramadan drama", "row.ramadanSub": "The season's spirit",
      "row.anime": "Anime universe", "row.animeSub": "For every dreamer",
      "row.top": "Editor's picks", "row.topSub": "Masterpieces you shouldn't miss",
      "meta.movie": "Movie", "meta.series": "Series",
      "count.items": "titles", "count.results": "results",
      "toast.added": "Added to your list", "toast.removed": "Removed from your list",
      "toast.copied": "Link copied", "toast.copyFail": "Could not copy",
      "toast.demo": "Demo mode — the live source is unavailable",
      "toast.accent": "New palette: ", "toast.share": "Share link ready",
      "toast.listEmpty": "Your list is already empty",
      "toast.loadFail": "Could not load content — check your connection",
      "toast.episodeFail": "Could not load episodes",
      "player.copy": "Copy link",
      "acc.gold": "Cinema gold", "acc.royal": "Royal violet",
      "acc.ember": "Ember", "acc.ice": "Ice",
      "age.all": "All ages",
    },
  };
  const t = (key) => (I18N[state.lang] && I18N[state.lang][key]) || I18N.ar[key] || key;

  /* ---------------------------------------------------------------
     Network
  --------------------------------------------------------------- */
  async function apiGet(params, { signal, timeout = 22000 } = {}) {
    const ctrl = new AbortController();
    const timer = setTimeout(() => ctrl.abort(), timeout);
    if (signal) signal.addEventListener("abort", () => ctrl.abort(), { once: true });
    const query = new URLSearchParams(params);
    try {
      const res = await fetch(`${API}?${query.toString()}`, {
        signal: ctrl.signal,
        headers: { Accept: "application/json" },
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      return await res.json();
    } finally {
      clearTimeout(timer);
    }
  }

  const proxyImage = (url, width = 420) =>
    !url ? "" : `${API}?route=image&u=${encodeURIComponent(url)}${width ? `&w=${width}` : ""}`;

  const streamProxy = (url, ua) =>
    `${API}?route=proxy&u=${encodeURIComponent(url)}&ua=${encodeURIComponent(ua || "")}`;

  /* ---------------------------------------------------------------
     Fallback catalogue (used only when the live source is down)
  --------------------------------------------------------------- */
  const DEMO = [
    ["فيلم Inception", 2010, 8.8, "movie", ["خيال علمي", "إثارة"], "لصّ محترف يسرق الأفكار من الأحلام يُكلَّف بمهمة مستحيلة: زرع فكرة داخل عقل رجل أعمال، فتتحوّل المهمة إلى رحلة بين طبقات الوعي."],
    ["فيلم Interstellar", 2014, 8.7, "movie", ["خيال علمي", "دراما"], "مع اقتراب الأرض من نهايتها، يقود طيّار فضائي فريقاً عبر ثقب دودي بحثاً عن موطن جديد للبشرية، ويترك وراءه ابنته التي تحمل سرّ النجاة."],
    ["فيلم The Dark Knight", 2008, 9.0, "movie", ["أكشن", "جريمة"], "باتمان يواجه الجوكر، عبقري الفوضى الذي يريد أن يغرق مدينة جوثام في الرعب ويختبر حدود العدالة والبطولة."],
    ["فيلم Parasite", 2019, 8.5, "movie", ["دراما", "إثارة"], "عائلة فقيرة تتسلل بذكاء إلى حياة عائلة ثرية، حتى ينكشف سرّ يقلب الجميع في لعبة طبقية قاسية."],
    ["فيلم Dune: Part Two", 2024, 8.5, "movie", ["خيال علمي", "مغامرة"], "بول أتريديز يتحد قبائل فريمن في حرب انتقام على كوكب أراكيس، وسط صراع بين الحب والنبوءة والسلطة."],
    ["فيلم Oppenheimer", 2023, 8.3, "movie", ["دراما", "تاريخي"], "قصة العالِم الذي صنع القنبلة الذرية، ورحلة الذنب والسياسة التي رافقت أخطر اختراع في التاريخ."],
    ["فيلم The Godfather", 1972, 9.2, "movie", ["جريمة", "دراما"], "حكاية عائلة كورليوني المافياوية، وانتقال السلطة من الأب الحكيم إلى الابن الذي لم يرد يوماً أن يكون رجل عائلة."],
    ["فيلم Spider-Man: Across the Spider-Verse", 2023, 8.6, "movie", ["أنيميشن", "أكشن"], "ميلز موراليس يعبر الأكوان ليصطدم بجيش من الرجال العنكبوت، ويقرر أن يكتب قانونه الخاص بالبطولة."],
    ["فيلم Whiplash", 2014, 8.5, "movie", ["دراما", "موسيقى"], "عازف طموح يواجه أستاذاً قاسياً يدفعه إلى حافة الجنون، في صراع بين العظمة والثمن الذي تطلبه."],
    ["فيلم The Shawshank Redemption", 1994, 9.3, "movie", ["دراما", "سجن"], "محكوم بالإعدام ظلماً يصنع من الصبر والأمل طريقاً للحرية، في واحدة من أعظم قصص الصداقة والنجاة."],
    ["مسلسل Breaking Bad", 2008, 9.5, "series", ["جريمة", "دراما"], "مدرّس كيمياء يتحول إلى إمبراطور مخدرات بعد تشخيصه بالسرطان، في تحوّل مرعب من الرجل العادي إلى الهاوية."],
    ["مسلسل Dark", 2017, 8.7, "series", ["غموض", "خيال"], "اختفاء طفل في بلدة ألمانية يفتح أبواب السفر عبر الزمن، ويجرّ أربع عائلات إلى حلقة مفرغة من الأسرار."],
    ["مسلسل The Last of Us", 2023, 8.7, "series", ["دراما", "مغامرة"], "بعد سقوط الحضارة، يرافق مهرّبٌ قاسٍ فتاةً تحمل سرّ العلاج، في رحلة عبر أمريكا المدمرة."],
    ["مسلسل Attack on Titan", 2013, 9.1, "series", ["أنمي", "أكشن"], "البشرية تحتمي خلف جدران عملاقة من العمالقة، وشاب يحلف أن يحرّر العالم بعد أن يفقد كل شيء."],
  ].map(([title, year, rating, type, genres, story], i) => ({
    id: `demo-${i + 1}`,
    realid: "",
    title: title.replace(/^(فيلم|مسلسل)\s/, ""),
    poster: "",
    year: String(year),
    rating,
    genres,
    quality: "1080p",
    type,
    story,
    demo: true,
    isNew: i < 4,
  }));

  function demoHome() {
    const movies = DEMO.filter((d) => d.type === "movie");
    const series = DEMO.filter((d) => d.type === "series");
    return {
      demo: true,
      hero: DEMO.slice(0, 6),
      rows: [
        { id: "latest", title: "أحدث الإضافات", icon: "sparkles", type: "all", items: DEMO.slice(0, 12) },
        { id: "movies", title: "أفلام مختارة", icon: "film", type: "movie", items: movies },
        { id: "series", title: "مسلسلات تستحق المتابعة", icon: "tv", type: "series", items: series },
        { id: "top", title: "اختيارات المحررين", icon: "flame", type: "movie", items: movies.slice().reverse() },
      ],
      categories: [
        { name: "أفلام أجنبي", type: "movie" }, { name: "أفلام عربي", type: "movie" },
        { name: "أفلام أنمي", type: "movie" }, { name: "مسلسلات أجنبي", type: "series" },
        { name: "مسلسلات عربي", type: "series" }, { name: "مسلسلات رمضان 2026", type: "series" },
      ],
    };
  }

  /* ---------------------------------------------------------------
     Image helpers
  --------------------------------------------------------------- */
  function posterFallback(title) {
    let hash = 0;
    for (let i = 0; i < title.length; i += 1) hash = (hash * 31 + title.charCodeAt(i)) % 360;
    const h1 = hash;
    const h2 = (hash + 52) % 360;
    const safe = esc(title).slice(0, 42);
    const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="420" height="630" viewBox="0 0 420 630">
      <defs>
        <linearGradient id="g" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stop-color="hsl(${h1} 55% 18%)"/>
          <stop offset="0.6" stop-color="hsl(${h2} 45% 10%)"/>
          <stop offset="1" stop-color="#06070d"/>
        </linearGradient>
        <radialGradient id="r" cx="0.3" cy="0.2" r="0.8">
          <stop offset="0" stop-color="hsl(${h1} 80% 62%)" stop-opacity="0.4"/>
          <stop offset="1" stop-color="hsl(${h1} 80% 62%)" stop-opacity="0"/>
        </radialGradient>
      </defs>
      <rect width="420" height="630" fill="url(#g)"/>
      <rect width="420" height="630" fill="url(#r)"/>
      <g fill="none" stroke="hsl(${h1} 70% 70%)" stroke-opacity="0.35">
        <rect x="120" y="240" width="180" height="130" rx="12"/>
        <circle cx="210" cy="305" r="34"/>
      </g>
      <path d="M200 288 L232 305 L200 322 Z" fill="hsl(${h1} 70% 72%)" fill-opacity="0.8"/>
      <text x="210" y="440" text-anchor="middle" font-family="Cairo, Arial, sans-serif" font-size="21" font-weight="700" fill="#f3f4fa">${safe}</text>
      <text x="210" y="472" text-anchor="middle" font-family="Sora, Arial, sans-serif" font-size="10" letter-spacing="5" fill="#f3c874" opacity="0.7">NOVA CINEMA</text>
    </svg>`;
    return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`;
  }

  function imageAttrs(item, width = 420) {
    const src = item.poster ? proxyImage(item.poster, width) : posterFallback(item.title);
    return `src="${esc(src)}" alt="${esc(item.title)}" loading="lazy" decoding="async" fetchpriority="low" data-fallback="${esc(posterFallback(item.title))}"`;
  }

  function wireImages(root) {
    $$("img[data-fallback]", root).forEach((img) => {
      if (img.dataset.wired) return;
      img.dataset.wired = "1";
      img.addEventListener("load", () => img.classList.add("is-loaded"), { once: true });
      img.addEventListener("error", () => {
        if (img.src !== img.dataset.fallback) img.src = img.dataset.fallback;
        img.classList.add("is-loaded");
      }, { once: true });
      if (img.complete && img.naturalWidth) img.classList.add("is-loaded");
    });
  }

  /* ---------------------------------------------------------------
     Toasts
  --------------------------------------------------------------- */
  function toast(message, type = "info", iconName = "sparkles") {
    const wrap = $("#toasts");
    if (!wrap) return;
    const node = document.createElement("div");
    node.className = `toast t-${type}`;
    node.innerHTML = `${icon(iconName)}<span>${esc(message)}</span>`;
    wrap.appendChild(node);
    setTimeout(() => {
      node.classList.add("is-out");
      setTimeout(() => node.remove(), 320);
    }, 3200);
  }

  /* ---------------------------------------------------------------
     Registry / item helpers
  --------------------------------------------------------------- */
  function register(items) {
    (items || []).forEach((item) => {
      if (item && item.id) state.registry.set(String(item.id), item);
    });
  }

  function watchLink(item) {
    return `${location.origin}/?id=${encodeURIComponent(item.id)}`;
  }

  function inList(id) {
    return state.list.some((entry) => String(entry.id) === String(id));
  }

  function persistList() {
    store.set(LS.list, state.list);
    updateListCount();
    $$(".card-save, .search-save").forEach((btn) => {
      const added = inList(btn.dataset.save);
      btn.classList.toggle("is-added", added);
      btn.innerHTML = icon(added ? "check" : "plus");
      btn.setAttribute("aria-label", added ? "إزالة من قائمتي" : "أضف إلى قائمتي");
    });
    const detailAdd = $("#detailAdd");
    if (detailAdd && state.detail.item) {
      const added = inList(state.detail.item.id);
      detailAdd.innerHTML = `${icon(added ? "check" : "plus")} <span>${t("btn.list")}</span>`;
      detailAdd.classList.toggle("is-added", added);
    }
    if (state.nav === "list" || !$("#myList").hidden) renderMyList();
  }

  function updateListCount() {
    const badge = $("#listCount");
    if (!badge) return;
    badge.textContent = String(state.list.length);
    badge.hidden = state.list.length === 0;
  }

  function toggleSave(id, forceRemove = false) {
    const item = state.registry.get(String(id));
    if (!item) return;
    const existing = state.list.findIndex((entry) => String(entry.id) === String(id));
    if (existing >= 0 || forceRemove) {
      if (existing >= 0) {
        state.list.splice(existing, 1);
        toast(t("toast.removed"), "info", "bookmark");
      }
    } else {
      state.list.unshift({
        id: item.id, realid: item.realid, title: item.title, poster: item.poster,
        year: item.year, rating: item.rating, type: item.type, genres: item.genres,
        quality: item.quality, story: item.story, seriesSlug: item.seriesSlug,
      });
      if (state.list.length > 120) state.list.length = 120;
      toast(t("toast.added"), "success", "check");
    }
    persistList();
    return state.list.some((entry) => String(entry.id) === String(id));
  }

  /* ---------------------------------------------------------------
     Cards
  --------------------------------------------------------------- */
  function metaLine(item) {
    const parts = [];
    if (item.year) parts.push(esc(item.year));
    if (item.type) parts.push(t(isSeries(item) ? "meta.series" : "meta.movie"));
    if (item.episodeNumber) parts.push(`ح ${esc(item.episodeNumber)}`);
    return parts.map((p) => `<span>${p}</span>`).join('<span class="dot"></span>');
  }

  function badges(item) {
    const out = [];
    if (item.quality) {
      const q = String(item.quality).replace(/\s*(WEB-?DL|BluRay|HDTV)\s*/i, "").trim() || item.quality;
      out.push(`<span class="badge badge-quality">${esc(q)}</span>`);
    }
    if (item.isNew) out.push('<span class="badge badge-new">جديد</span>');
    if (out.length === 0) return "";
    const rating = item.rating
      ? `<span class="badge badge-rating">${icon("star")}${Number(item.rating).toFixed(1)}</span>` : "";
    return `<div class="card-badges"><div class="badge-group">${out.join("")}</div>${rating}</div>`;
  }

  function progressFor(id) {
    const entry = state.progress.find((p) => String(p.id) === String(id));
    if (!entry || !entry.duration) return 0;
    return clamp((entry.time / entry.duration) * 100, 2, 98);
  }

  function cardHTML(item, opts = {}) {
    const percent = progressFor(item.id);
    const saved = inList(item.id);
    const rank = opts.rank
      ? `<span class="top10-rank" aria-hidden="true">${opts.rank}</span>` : "";
    const clickable = opts.noOpen ? "" : `data-open="${esc(item.id)}" tabindex="0" role="button"`;
    return `
      <article class="card ${opts.rank ? "top10-item" : ""}" ${clickable} data-id="${esc(item.id)}" style="--i:${opts.index || 0}">
        ${rank}
        <div class="card-poster">
          <img ${imageAttrs(item, opts.big ? 560 : 400)}>
          <div class="card-shade"></div>
          ${badges(item)}
          <div class="card-play"><span>${icon("play")}</span></div>
          ${opts.noSave ? "" : `<button class="card-save ${saved ? "is-added" : ""}" data-save="${esc(item.id)}" aria-label="أضف إلى قائمتِي">${icon(saved ? "check" : "plus")}</button>`}
          ${percent ? `<div class="card-progress"><span style="width:${percent}%"></span></div>` : ""}
        </div>
        <div class="card-body">
          <h3 class="card-title">${opts.highlight ? highlightTitle(item.title, opts.highlight) : esc(item.title)}</h3>
          <div class="card-sub">${metaLine(item)}</div>
        </div>
      </article>`;
  }

  function cardsHTML(items, opts = {}) {
    register(items);
    return items.map((item, i) => cardHTML(item, { ...opts, index: i })).join("");
  }

  function highlightTitle(title, query) {
    const text = String(title == null ? "" : title);
    const needle = String(query || "").trim();
    if (!needle) return esc(text);
    const index = text.toLowerCase().indexOf(needle.toLowerCase());
    if (index < 0) return esc(text);
    return `${esc(text.slice(0, index))}<mark>${esc(text.slice(index, index + needle.length))}</mark>${esc(text.slice(index + needle.length))}`;
  }

  function searchRowHTML(item, query) {
    const saved = inList(item.id);
    const rating = item.rating ? `${icon("star")}${Number(item.rating).toFixed(1)}` : "";
    const genres = (item.genres || []).slice(0, 3)
      .map((g) => `<span>${esc(g)}</span>`).join("");
    return `
      <article class="search-item" data-open="${esc(item.id)}" tabindex="0" role="button" data-id="${esc(item.id)}">
        <span class="search-thumb">
          <img ${imageAttrs(item, 200)}>
          ${item.quality ? `<span class="search-quality">${esc(String(item.quality).replace(/\s*(WEB-?DL|BluRay|HDTV)\s*/i, "").trim() || item.quality)}</span>` : ""}
        </span>
        <span class="search-copy">
          <span class="search-name">${query ? highlightTitle(item.title, query) : esc(item.title)}</span>
          <span class="search-meta">
            ${item.year ? `<span>${esc(item.year)}</span>` : ""}
            ${item.type ? `<span>${t(isSeries(item) ? "meta.series" : "meta.movie")}</span>` : ""}
            ${item.episodeNumber ? `<span>ح ${esc(item.episodeNumber)}</span>` : ""}
            ${rating ? `<span class="search-rating">${rating}</span>` : ""}
          </span>
          ${genres ? `<span class="search-tags">${genres}</span>` : ""}
        </span>
        <span class="search-side">
          <button class="search-save ${saved ? "is-added" : ""}" data-save="${esc(item.id)}" aria-label="حفظ">${icon(saved ? "check" : "plus")}</button>
          <span class="search-go">${icon("play")}<span>${state.lang === "ar" ? "مشاهدة" : "Watch"}</span></span>
        </span>
      </article>`;
  }

  function skeletonSearchRows(count) {
    return Array.from({ length: count }).map(() => `
      <article class="search-item skeleton-card">
        <span class="search-thumb skeleton"></span>
        <span class="search-copy">
          <span class="search-name skeleton" style="width:62%"></span>
          <span class="search-meta skeleton" style="width:38%"></span>
        </span>
      </article>`).join("");
  }

  function skeletonCards(count) {
    return Array.from({ length: count }).map(() => `
      <article class="card skeleton-card">
        <div class="card-poster skeleton"></div>
        <div class="card-title skeleton"></div>
        <div class="card-sub skeleton"></div>
      </article>`).join("");
  }

  /* ---------------------------------------------------------------
     Hero
  --------------------------------------------------------------- */
  const FALLBACK_STORY = "تجربة سينمائية عالمية: آلاف الأفلام والمسلسلات والأنمي، بحث فوري، ومشغل فاخر بجودة عالية — كل ما تحتاجه لليلة سينما لا تُنسى.";

  function setHero(items) {
    state.hero.items = (items || []).slice(0, 6);
    state.hero.index = 0;
    renderHero(0, true);
    buildDots();
    startHeroTimer();
  }

  function buildDots() {
    const dots = $("#heroDots");
    if (!dots) return;
    dots.innerHTML = state.hero.items.map((item, i) =>
      `<button class="hero-dot ${i === 0 ? "is-active" : ""}" data-hero-dot="${i}" role="tab" aria-label="${esc(item.title)}"></button>`
    ).join("");
  }

  function renderHero(index, first = false) {
    const items = state.hero.items;
    if (!items.length) return;
    const item = items[index];
    const hero = $("#hero");
    const bg = $("#heroBg");
    const poster = $("#heroPoster");
    const title = $("#heroTitle");
    const meta = $("#heroMeta");
    const story = $("#heroStory");
    const counter = $("#heroCounter");
    const frame = $("#heroPosterFrame");
    if (!item || !title) return;

    hero.classList.add("is-changing");
    setTimeout(() => hero.classList.remove("is-changing"), 120);

    const nextSrc = item.poster ? proxyImage(item.poster, 1600) : posterFallback(item.title);
    const p = new Image();
    p.onload = () => { bg.src = nextSrc; bg.alt = item.title; };
    p.onerror = () => { bg.src = nextSrc; };
    p.src = nextSrc;
    if (first) bg.src = nextSrc;

    poster.src = item.poster ? proxyImage(item.poster, 640) : posterFallback(item.title);
    poster.alt = item.title;
    poster.onerror = () => { poster.src = posterFallback(item.title); };
    title.textContent = item.title || "NOVA CINEMA";
    story.textContent = item.story || FALLBACK_STORY;

    const chips = [];
    if (item.rating) chips.push(`<span class="meta-chip rating">${icon("star")}<b>${Number(item.rating).toFixed(1)}</b></span>`);
    if (item.year) chips.push(`<span class="meta-chip">${esc(item.year)}</span>`);
    if (item.quality) chips.push(`<span class="meta-chip quality">${esc(String(item.quality).split(" ")[0])}</span>`);
    chips.push(`<span class="meta-chip type">${t(isSeries(item) ? "meta.series" : "meta.movie")}</span>`);
    (item.genres || []).slice(0, 2).forEach((g) => chips.push(`<span class="meta-chip">${esc(g)}</span>`));
    meta.innerHTML = chips.join("");

    frame.dataset.id = item.id;
    $("#heroPosterTag").textContent = item.quality ? String(item.quality).split(" ")[0] : "NOVA";
    $("#heroFcTitle").textContent = item.title;
    $("#heroFcSub").textContent = (item.genres && item.genres[0]) || t("hero.fc");
    counter.textContent = `${String(index + 1).padStart(2, "0")} / ${String(items.length).padStart(2, "0")}`;

    const added = inList(item.id);
    const addBtn = $("#heroAdd");
    addBtn.classList.toggle("is-added", added);
    addBtn.innerHTML = icon(added ? "check" : "plus");
    $("#heroPlay").dataset.id = item.id;
    $("#heroInfo").dataset.id = item.id;

    $$(".hero-dot").forEach((dot, i) => dot.classList.toggle("is-active", i === index));
    preloadNext(index);
  }

  function preloadNext(index) {
    const next = state.hero.items[(index + 1) % state.hero.items.length];
    if (next && next.poster) {
      const img = new Image();
      img.src = proxyImage(next.poster, 640);
    }
  }

  function goHero(delta) {
    if (state.hero.items.length < 2) return;
    const next = (state.hero.index + delta + state.hero.items.length) % state.hero.items.length;
    state.hero.index = next;
    renderHero(next);
    startHeroTimer();
  }

  function startHeroTimer() {
    clearInterval(state.hero.timer);
    if (state.hero.items.length < 2) return;
    state.hero.timer = setInterval(() => {
      if (document.hidden) return;
      const next = (state.hero.index + 1) % state.hero.items.length;
      state.hero.index = next;
      renderHero(next);
    }, 9000);
  }

  function heroCurrent() {
    return state.hero.items[state.hero.index] || null;
  }

  /* ---------------------------------------------------------------
     Home rendering
  --------------------------------------------------------------- */
  function renderHome(data) {
    state.home = data;
    const heroItems = data.hero && data.hero.length ? data.hero : (data.rows && data.rows[0] ? data.rows[0].items : []);
    register(heroItems);
    setHero(heroItems);
    renderChips(data.categories || []);
    renderRows(data.rows || []);
    renderTop10((data.rows && data.rows[0] ? data.rows[0].items : heroItems).slice(0, 10));
    renderHomeContinue();
    $("#apiStatus").hidden = false;
    const statusWrap = $("#apiStatus");
    const label = statusWrap.querySelector("span:last-child");
    if (label) label.textContent = data.demo ? "نسخة احتياطية" : t("status.live");
    if (data.demo) {
      $("#apiStatus .pulse-dot").style.background = "var(--accent)";
    }
  }

  function renderHomeContinue() {
    const section = $("#homeContinue");
    const track = $("#homeContinueTrack");
    if (!section || !track) return;
    const progress = (store.get(LS.progress, []) || [])
      .filter((p) => p && p.duration && p.time > 20 && p.time < p.duration - 15)
      .slice(0, 10);
    if (!progress.length) { section.hidden = true; return; }
    section.hidden = false;
    track.innerHTML = progress.map((p) => {
      const percent = clamp((p.time / p.duration) * 100, 2, 98);
      const mins = Math.max(0, Math.round((p.duration - p.time) / 60));
      const label = mins
        ? (state.lang === "ar" ? `باقي ${mins} دقيقة` : `${mins} min left`)
        : (state.lang === "ar" ? "أكمل المشاهدة" : "Resume");
      return `
        <button class="continue-card" data-continue="${esc(p.id)}">
          <img src="${p.poster ? esc(proxyImage(p.poster, 160)) : esc(posterFallback(p.title))}" alt="" loading="lazy"
               onerror="this.src='${esc(posterFallback(p.title))}'">
          <div class="continue-info">
            <strong>${esc(p.title)}</strong>
            <span>${esc(label)}</span>
            <div class="continue-bar"><i style="width:${percent}%"></i></div>
          </div>
        </button>`;
    }).join("");
  }

  function renderChips(categories) {
    const row = $("#chipRow");
    if (!row) return;
    const base = [
      { name: "الكل", value: "", type: "all", icon: "grid" },
      { name: "أفلام", value: "__movies", type: "movie", icon: "film" },
      { name: "مسلسلات", value: "__series", type: "series", icon: "tv" },
      ...categories.map((c) => ({ name: c.name, value: c.name, type: c.type, icon: "sparkles" })),
    ];
    row.innerHTML = base.map((chip, i) => `
      <button class="chip ${i === 0 ? "is-active" : ""}" data-chip="${esc(chip.value)}" data-chip-type="${chip.type}">
        ${icon(chip.icon)} ${esc(chip.name)}
      </button>`).join("");
  }

  function rowHeading(row) {
    const i18nTitle = I18N[state.lang][`row.${row.id}`];
    const i18nSub = I18N[state.lang][`row.${row.id}Sub`];
    return { title: i18nTitle || row.title, sub: i18nSub || row.subtitle || "" };
  }

  function renderRows(rows) {
    const wrap = $("#rows");
    if (!wrap) return;
    wrap.innerHTML = rows.map((row) => {
      const head = rowHeading(row);
      return `
        <section class="section rail" data-row="${esc(row.id)}">
          <div class="rail-head">
            <div class="rail-title-wrap">
              <span class="rail-icon">${icon(row.icon || "film")}</span>
              <div class="rail-titles">
                <h2 class="rail-title">${esc(head.title)}</h2>
                ${head.sub ? `<div class="rail-sub">${esc(head.sub)}</div>` : ""}
              </div>
            </div>
            <div class="rail-tools">
              <button class="rail-view" data-row-more="${esc(row.id)}">
                <span>عرض الكل</span> ${icon(state.lang === "ar" ? "chevron-left" : "chevron-right")}
              </button>
              <button class="rail-arrow" data-scroll="prev" aria-label="السابق">${icon(state.lang === "ar" ? "chevron-right" : "chevron-left")}</button>
              <button class="rail-arrow" data-scroll="next" aria-label="التالي">${icon(state.lang === "ar" ? "chevron-left" : "chevron-right")}</button>
            </div>
          </div>
          <div class="rail-scroller" tabindex="0">${cardsHTML(row.items || [])}</div>
        </section>`;
    }).join("");
    wireImages(wrap);
  }

  function renderTop10(items) {
    const section = $("#top10Section");
    const track = $("#top10Track");
    if (!section || !track) return;
    if (!items.length) { section.hidden = true; return; }
    section.hidden = false;
    track.innerHTML = items.map((item, i) => cardHTML(item, { rank: i + 1, index: i, noSave: true })).join("");
    register(items);
    wireImages(track);
  }

  /* ---------------------------------------------------------------
     Browse / grid
  --------------------------------------------------------------- */
  function sorted(items) {
    const copy = items.slice();
    const mode = state.filters.sort;
    if (mode === "rating") copy.sort((a, b) => (b.rating || 0) - (a.rating || 0));
    else if (mode === "year") copy.sort((a, b) => (parseInt(b.year, 10) || 0) - (parseInt(a.year, 10) || 0));
    else if (mode === "title") copy.sort((a, b) => String(a.title).localeCompare(String(b.title), "ar"));
    return copy;
  }

  function gridParams(page) {
    const params = { route: "posts", page, type: state.filters.type };
    if (state.filters.category) params.category = state.filters.category;
    return params;
  }

  async function hydrateCatalogue() {
    if (state.hydrated) return;
    state.hydrated = true;
    const seen = new Set(searchPool().map((item) => String(item.id)));
    for (let page = 2; page <= 4; page += 1) {
      try {
        const data = await apiGet({ route: "posts", type: "all", page }, { timeout: 15000 });
        const fresh = (data.items || []).filter((item) => item && item.id && !seen.has(String(item.id)));
        fresh.forEach((item) => seen.add(String(item.id)));
        register(fresh);
        if (!data.hasMore) break;
      } catch { break; }
      await new Promise((resolve) => setTimeout(resolve, 1200));
    }
  }

  async function loadGrid({ reset = false } = {}) {
    if (state.grid.loading) return;
    if (reset) {
      state.grid = { page: 0, hasMore: true, loading: false, items: [], total: 0, seeded: false };
      $("#grid").innerHTML = skeletonCards(12);
      $("#gridEmpty").hidden = true;
      $("#gridEnd").hidden = true;
      $("#gridLoader").hidden = true;
      $("#loadMore").hidden = true;
    }
    if (!state.grid.hasMore) return;
    state.grid.loading = true;
    $("#gridLoader").hidden = false;

    try {
      const data = await apiGet(gridParams(state.grid.page + 1));
      const items = sorted(data.items || []);
      if (items.length === 0 && state.grid.page === 0) {
        $("#grid").innerHTML = "";
        $("#gridEmpty").hidden = false;
      }
      state.grid.items.push(...items);
      state.grid.page += 1;
      state.grid.total = data.total || state.grid.total;
      state.grid.hasMore = !!(data.hasMore && items.length);
      if (state.grid.page === 1 && !state.grid.seeded) {
        $("#grid").innerHTML = "";
        state.grid.seeded = true;
      }
      register(items);
      const holder = document.createElement("div");
      holder.innerHTML = items.map((item, i) => cardHTML(item, { index: i })).join("");
      $("#grid").append(...holder.children);
      wireImages($("#grid"));
      $("#resultCount").textContent = `${state.grid.total || state.grid.items.length} ${t("count.items")}`;
      $("#gridEnd").hidden = state.grid.hasMore || !state.grid.items.length;
      $("#loadMore").hidden = !state.grid.hasMore;
      if (!state.grid.hasMore && state.grid.items.length) $("#gridEnd").hidden = false;
    } catch (err) {
      if (state.grid.page === 0) {
        $("#grid").innerHTML = "";
        $("#gridEmpty").hidden = false;
        toast(t("toast.loadFail"), "error", "info");
      }
    } finally {
      state.grid.loading = false;
      $("#gridLoader").hidden = true;
      $("#loadMore").classList.remove("is-loading");
    }
  }

  async function applyFilters(patch, { scroll = true } = {}) {
    Object.assign(state.filters, patch || {});
    $$("#typeFilter .seg").forEach((seg) => seg.classList.toggle("is-active", seg.dataset.type === state.filters.type));
    const select = $("#categorySelect");
    if (select) select.value = state.filters.category;
    $$(".chip").forEach((chip) => {
      const value = chip.dataset.chip;
      const active =
        (!state.filters.category && state.filters.type === "all" && value === "") ||
        (state.filters.category && value === state.filters.category) ||
        (value === "__movies" && !state.filters.category && state.filters.type === "movie") ||
        (value === "__series" && !state.filters.category && state.filters.type === "series");
      chip.classList.toggle("is-active", !!active);
    });
    $("#browseTitle").innerHTML = `${state.filters.category ? esc(state.filters.category) : (state.filters.type === "series" ? "مسلسلات" : state.filters.type === "movie" ? "أفلام" : "اكتشف العالم")}<span class="title-dot">.</span>`;
    await loadGrid({ reset: true });
    if (scroll) {
      const target = $("#browse");
      const top = target.getBoundingClientRect().top + window.scrollY - 84;
      window.scrollTo({ top, behavior: "smooth" });
    }
  }

  function openRow(rowId) {
    const row = (state.home && state.home.rows || []).find((r) => r.id === rowId);
    if (!row) return;
    if (row.category) return applyFilters({ type: row.type, category: row.category });
    return applyFilters({ type: row.type || "all", category: "" });
  }

  /* ---------------------------------------------------------------
     Detail modal
  --------------------------------------------------------------- */
  const modalState = { open: null, lastFocus: null };

  function lockBody(lock) {
    if (lock) document.body.classList.add("is-locked");
    else document.body.classList.remove("is-locked");
  }

  function openOverlay(node) {
    modalState.lastFocus = document.activeElement;
    node.hidden = false;
    node.classList.remove("is-closing");
    void node.offsetWidth; // commit the starting state so the transition still runs
    node.classList.add("is-open");
    lockBody(true);
  }

  function closeOverlay(node) {
    if (!node || node.hidden) return;
    node.classList.remove("is-open");
    node.classList.add("is-closing");
    setTimeout(() => {
      node.classList.add("is-closing");
      node.hidden = true;
      node.classList.remove("is-closing");
      if (!$(".overlay:not([hidden])")) lockBody(false);
    }, 250);
  }

  async function openDetail(id) {
    const seed = state.registry.get(String(id));
    const overlay = $("#detailOverlay");
    if (!overlay) return;

    state.detail = { item: seed || null, seasons: [], episodes: [], activeSeason: 0 };
    $("#seasonsBlock").hidden = true;
    fillDetail(seed);
    openOverlay(overlay);
    if (history.replaceState) history.replaceState({ id }, "", `?id=${encodeURIComponent(id)}`);

    if (!seed || seed.demo) {
      $("#seasonsBlock").hidden = true;
      return;
    }

    try {
      const data = await apiGet({ route: "detail", id });
      if (!data.post) return;
      const item = { ...data.post, ...(seed || {}) };
      register([item]);
      state.detail.item = item;
      state.detail.seasons = data.seasons || [];
      fillDetail(item);
      renderSeasons();
      if (state.detail.seasons.length) {
        const season = state.detail.seasons[0];
        loadSeason(0);
      }
    } catch {
      /* keep seeded data */
    }
  }

  function fillDetail(item) {
    if (!item) return;
    $("#detailTitle").textContent = item.title || "—";
    $("#detailBg").src = item.poster ? proxyImage(item.poster, 1000) : posterFallback(item.title);
    const poster = $("#detailPoster");
    poster.src = item.poster ? proxyImage(item.poster, 520) : posterFallback(item.title);
    poster.onerror = () => { poster.src = posterFallback(item.title); };
    $("#detailType").textContent = t(isSeries(item) ? "meta.series" : "meta.movie");
    $("#detailStory").textContent = item.story || FALLBACK_STORY;

    const chips = [];
    if (item.rating) chips.push(`<span class="meta-chip rating">${icon("star")}<b>${Number(item.rating).toFixed(1)}</b></span>`);
    if (item.year) chips.push(`<span class="meta-chip">${esc(item.year)}</span>`);
    if (item.quality) chips.push(`<span class="meta-chip quality">${esc(String(item.quality).split(" ")[0])}</span>`);
    if (item.duration) chips.push(`<span class="meta-chip">${esc(item.duration)}</span>`);
    if (item.country && item.country.length) chips.push(`<span class="meta-chip">${esc(item.country[0])}</span>`);
    $("#detailMeta").innerHTML = chips.join("");

    $("#detailGenres").innerHTML = (item.genres || [])
      .map((g) => `<span class="chip" style="pointer-events:none">${esc(g)}</span>`).join("");

    const cast = [];
    if (item.actors && item.actors.length) {
      cast.push(`<span class="cast-label">بطولة</span>`);
      item.actors.slice(0, 8).forEach((actor) => cast.push(`<span class="cast-chip">${esc(actor)}</span>`));
    }
    if (item.director && item.director.length) {
      cast.push(`<span class="cast-label">إخراج</span>`);
      item.director.slice(0, 2).forEach((d) => cast.push(`<span class="cast-chip">${esc(d)}</span>`));
    }
    $("#detailCast").innerHTML = cast.join("");

    const added = inList(item.id);
    const addBtn = $("#detailAdd");
    addBtn.innerHTML = `${icon(added ? "check" : "plus")} <span>${t("btn.list")}</span>`;
    addBtn.classList.toggle("is-added", added);
    $("#detailShare").dataset.id = item.id;
    $("#detailPlay").dataset.id = item.id;
  }

  function renderSeasons() {
    const block = $("#seasonsBlock");
    const strip = $("#seasonStrip");
    const seasons = state.detail.seasons;
    if (!seasons.length) { block.hidden = true; return; }
    block.hidden = false;
    $("#seasonCount").textContent = `${seasons.length} ${state.lang === "ar" ? "موسم" : "seasons"}`;
    strip.innerHTML = seasons.map((s, i) => `
      <button class="season-tab ${i === 0 ? "is-active" : ""}" data-season="${i}">${esc(s.name)}</button>
    `).join("");
  }

  async function loadSeason(index) {
    const season = state.detail.seasons[index];
    if (!season) return;
    state.detail.activeSeason = index;
    $$(".season-tab").forEach((tab, i) => tab.classList.toggle("is-active", i === index));
    const grid = $("#episodesGrid");
    grid.innerHTML = `<div class="grid-loader" style="padding:20px 0"><span class="spinner sm"></span></div>`;
    try {
      const data = await apiGet({ route: "episodes", season_slug: season.slug });
      const eps = data.episodes || [];
      state.detail.episodes = eps;
      register(eps);
      if (!eps.length) {
        grid.innerHTML = `<p class="episodes-empty">لا توجد حلقات متاحة لهذا الموسم حالياً.</p>`;
        return;
      }
      grid.innerHTML = eps.map((ep, i) => `
        <button class="episode" data-episode="${i}" data-open-ep="${esc(ep.id)}">
          <span class="episode-num">${esc(ep.episodeNumber || i + 1)}</span>
          <span class="episode-name">حلقة ${esc(ep.episodeNumber || i + 1)}</span>
        </button>`).join("");
    } catch {
      grid.innerHTML = `<p class="episodes-empty">${t("toast.episodeFail")}</p>`;
    }
  }

  function detailPlayTarget() {
    const { item, seasons, episodes } = state.detail;
    if (seasons.length && episodes.length) return episodes[0];
    return item;
  }

  function closeDetail() {
    closeOverlay($("#detailOverlay"));
    if (history.replaceState) {
      const url = location.pathname + location.search.replace(/[?&]id=[^&]+/, "").replace(/^&/, "?");
      history.replaceState({}, "", url === location.pathname + "?" ? location.pathname : url);
    }
  }

  async function shareItem(id) {
    const item = state.registry.get(String(id)) || state.detail.item;
    if (!item) return;
    const url = watchLink(item);
    const payload = { title: `${item.title} — NOVA CINEMA`, text: item.story || "", url };
    try {
      if (navigator.share) {
        await navigator.share(payload);
      } else {
        await navigator.clipboard.writeText(url);
        toast(t("toast.copied"), "success", "copy");
      }
    } catch {
      toast(t("toast.share"), "info", "share");
    }
  }

  /* ---------------------------------------------------------------
     Player
  --------------------------------------------------------------- */
  function setPlayerUI(item) {
    $("#playerTitle").textContent = item.title || "—";
    $("#playerQuality").textContent = `${item.quality ? String(item.quality).split(" ")[0] : "AUTO"} · HLS`;
    $("#playerSources").innerHTML = `<span class="source-chip is-active">NOVA · 1</span>`;
    $("#playerError").hidden = true;
    $("#playerLoading").hidden = false;
  }

  async function playItem(item) {
    if (!item) return;
    if (item.demo) {
      toast(t("toast.demo"), "info", "info");
      return;
    }
    state.player.item = item;
    state.player.realid = item.realid || item.id;
    setPlayerUI(item);
    openOverlay($("#playerOverlay"));
    $("#playerLoading").hidden = false;
    $("#playerError").hidden = true;

    try {
      let data = null;
      const itemId = String(item.id || "");
      const isMySeed = itemId.includes("myseed.tv") || itemId.startsWith("http");
      if (isMySeed) {
        const res = await MYSEED.resolve(itemId);
        if (res && res.ok && res.url) {
          data = { url: res.url, proxied: "", type: res.type || (res.url.includes(".m3u8") ? "hls" : "mp4"), userAgent: "", referer: res.referer || "" };
        } else {
          throw new Error("resolve failed");
        }
      } else {
        data = await apiGet({ route: "stream", realid: state.player.realid }, { timeout: 25000 });
      }
      if (!data || !data.url) throw new Error("no stream");
      await attachStream(item, data);
    } catch (err) {
      console.error("play error", err);
      showPlayerError();
    }
  }

  function showPlayerError() {
    $("#playerLoading").hidden = true;
    $("#playerError").hidden = false;
  }

  async function attachStream(item, data) {
    const video = $("#novaVideo");
    const url = data.proxied || streamProxy(data.url, data.userAgent);
    state.player.url = data.url;
    state.player.proxied = url;

    destroyPlayer();

    const isHls = /\.m3u8(\?|$)/i.test(data.url) || /mpegurl/i.test(data.url);

    if (isHls && window.Hls && window.Hls.isSupported()) {
      const hls = new window.Hls({
        maxBufferLength: 30,
        maxMaxBufferLength: 60,
        enableWorker: true,
        lowLatencyMode: false,
        backBufferLength: 30,
      });
      state.player.hls = hls;
      hls.loadSource(url);
      hls.attachMedia(video);
      hls.on(window.Hls.Events.MANIFEST_PARSED, () => {
        $("#playerLoading").hidden = true;
        tryPlay(video);
      });
      hls.on(window.Hls.Events.ERROR, (_evt, payload) => {
        if (!payload || !payload.fatal) return;
        if (payload.type === window.Hls.ErrorTypes.NETWORK_ERROR && (payload.details || "").includes("manifest")) {
          showPlayerError();
          return;
        }
        if (payload.type === window.Hls.ErrorTypes.MEDIA_ERROR) {
          try { hls.recoverMediaError(); } catch { showPlayerError(); }
        } else {
          showPlayerError();
        }
      });
    } else {
      video.src = url;
      video.addEventListener("loadedmetadata", () => {
        $("#playerLoading").hidden = true;
        tryPlay(video);
      }, { once: true });
      video.addEventListener("error", showPlayerError, { once: true });
    }

    initPlyr(video);
  }

  function tryPlay(video) {
    const item = state.player.item;
    const progress = state.progress.find((p) => String(p.id) === String(item && item.id));
    if (progress && progress.time > 5 && (!progress.duration || progress.time < progress.duration - 10)) {
      try { video.currentTime = progress.time; } catch { /* ignore */ }
    }
    const playPromise = video.play();
    if (playPromise && playPromise.catch) playPromise.catch(() => { /* autoplay blocked */ });
  }

  function initPlyr(video) {
    if (!window.Plyr) return;
    try {
      const player = new window.Plyr(video, {
        controls: ["play-large", "rewind", "play", "fast-forward", "progress", "current-time", "mute", "settings", "fullscreen"],
        settings: ["speed", "quality", "captions"],
        speed: { selected: 1, options: [0.75, 1, 1.25, 1.5, 2] },
        seekTime: 10,
        keyboard: { focused: true, global: false },
        tooltips: { controls: true, seek: true },
        i18n: state.lang === "ar" ? {
          restart: "إعادة", rewind: "رجوع %s ثانية", fastForward: "تقديم %s ثانية",
          play: "تشغيل", pause: "إيقاف", seek: "تقديم",
          seekLabel: "%d", played: "تم التشغيل", currentTime: "الوقت الحالي",
          duration: "المدة", volume: "الصوت", mute: "كتم", unmute: "إلغاء الكتم",
          enableCaptions: "تفعيل الترجمة", disableCaptions: "إيقاف الترجمة",
          pictureInPicture: "صورة داخل صورة", exitPictureInPicture: "خروج من الصورة داخل صورة",
          enterFullscreen: "شاشة كاملة", exitFullscreen: "خروج من الشاشة الكاملة",
          frameTitle: "مشغل %s", captions: "الترجمة", settings: "إعدادات", speed: "السرعة",
          normal: "عادي", quality: "الجودة", loop: "تكرار", start: "بداية", end: "نهاية",
        } : undefined,
        quality: {
          default: "auto",
          options: [
            { text: "1080p", value: "1080p" },
            { text: "720p", value: "720p" },
            { text: "480p", value: "480p" },
            { text: "360p", value: "360p" },
            { text: "240p", value: "240p" },
            { text: "144p", value: "144p" },
          ],
        },
      });
      state.player.plyr = player;
      const stage = $(".player-stage");
      const volumeToggle = $("#playerVolumeToggle");
      const volumeMenu = $("#playerVolumeMenu");
      if (stage && !stage.dataset.tapControlsWired) {
        stage.dataset.tapControlsWired = "1";
        stage.addEventListener("click", (event) => {
          if (event.target.closest(".plyr__controls, .player-volume-control")) return;
          stage.classList.toggle("nova-controls-hidden");
        });
      }
      if (stage) stage.classList.add("nova-controls-hidden");
      if (volumeToggle && volumeMenu) {
        volumeToggle.onclick = (event) => {
          event.stopPropagation();
          volumeMenu.hidden = !volumeMenu.hidden;
          volumeToggle.setAttribute("aria-expanded", String(!volumeMenu.hidden));
          stage && stage.classList.remove("nova-controls-hidden");
        };
        $$('[data-volume-level]', volumeMenu).forEach((option) => {
          option.onclick = (event) => {
            event.stopPropagation();
            player.muted = false;
            player.volume = Number(option.dataset.volumeLevel);
            $$('[data-volume-level]', volumeMenu).forEach((item) => item.setAttribute(
              "aria-checked", String(item === option)
            ));
            volumeMenu.hidden = true;
            volumeToggle.setAttribute("aria-expanded", "false");
          };
        });
        player.on("volumechange", () => {
          const active = $$('[data-volume-level]', volumeMenu).find((item) =>
            Math.abs(Number(item.dataset.volumeLevel) - player.volume) < 0.02
          );
          $$('[data-volume-level]', volumeMenu).forEach((item) => item.setAttribute(
            "aria-checked", String(!player.muted && item === active)
          ));
        });
      }
      player.on("timeupdate", () => saveProgress(player.currentTime, player.duration));
      player.on("ended", () => {
        saveProgress(player.currentTime, player.duration);
        const overlay = $("#playerOverlay");
        if (overlay) {
          overlay.classList.add("is-closing");
          setTimeout(() => {
            overlay.classList.remove("is-closing");
            overlay.hidden = true;
            lockBody(false);
          }, 250);
        }
      });
      player.on("playing", () => { $("#playerLoading").hidden = true; });
      $("#playerLoading").hidden = true;
      // Double-click zoom/toggle fullscreen feature
      video.ondblclick = () => {
        if (video.plyr) {
          video.plyr.fullscreen.toggle();
        } else if (video.requestFullscreen) {
          video.requestFullscreen();
        }
      };
      // Picture-in-picture support
      if (video.plyr && video.plyr.pictureInPicture) {
        video.plyr.pictureInPicture.enable();
        const pipBtn = document.getElementById("playerPictureInPicture");
        if (pipBtn) {
          pipBtn.replaceWith(pipBtn.cloneNode(true));
          const newPipBtn = document.getElementById("playerPictureInPicture");
          newPipBtn.addEventListener("click", () => {
            video.plyr.pictureInPicture.toggle();
          });
        }
      }
      // Description overlay during playback
      const descriptionText = state.player.item ? state.player.item.story || FALLBACK_STORY : FALLBACK_STORY;
      const descEl = document.getElementById("playerDescription");
      if (descEl) {
        descEl.textContent = descriptionText;
        descEl.style.display = state.player.item ? "block" : "none";
        descEl.classList.toggle("is-visible", !!state.player.item);
      }

    } catch (e) {
      /* player still usable natively */
    }
  }

  function saveProgress(time, duration) {
    const item = state.player.item;
    if (!item || !duration || !isFinite(duration) || duration < 30) return;
    const now = Date.now();
    if (now - state.player.saveAt < 4000) return;
    state.player.saveAt = now;
    const entry = {
      id: item.id, title: item.title, poster: item.poster, type: item.type,
      time: Math.floor(time), duration: Math.floor(duration), updated: now,
      year: item.year,
    };
    state.progress = [entry, ...state.progress.filter((p) => String(p.id) !== String(item.id))].slice(0, 20);
    store.set(LS.progress, state.progress);
  }

  function destroyPlayer() {
    const video = $("#novaVideo");
    try { if (state.player.plyr) state.player.plyr.destroy(); } catch { /* ignore */ }
    state.player.plyr = null;
    try { if (state.player.hls) state.player.hls.destroy(); } catch { /* ignore */ }
    state.player.hls = null;
    try { video.pause(); video.removeAttribute("src"); video.load(); } catch { /* ignore */ }
  }

  async function closePlayer() {
    saveProgress(state.player.plyr ? state.player.plyr.currentTime : 0,
      state.player.plyr ? state.player.plyr.duration : 0);
    destroyPlayer();
    closeOverlay($("#playerOverlay"));
  }

  /* ---------------------------------------------------------------
     Search
  --------------------------------------------------------------- */
  function openSearch() {
    const overlay = $("#searchOverlay");
    openOverlay(overlay);
    state.search.degraded = false;
    renderRecent();
    renderTrending();
    updateSearchChrome();
    setTimeout(() => $("#searchInput").focus(), 80);
    const initial = new URLSearchParams(location.search).get("q");
    if (initial && !$("#searchInput").value) {
      $("#searchInput").value = initial;
      runSearch(initial);
    }
  }

  function closeSearch() {
    closeOverlay($("#searchOverlay"));
    state.search.query = "";
    state.search.server = [];
    state.search.local = [];
    state.search.results = [];
    $("#searchInput").value = "";
    $("#searchIdle").hidden = false;
    $("#searchResults").hidden = true;
    $("#searchTiming").textContent = "";
    updateSearchChrome();
  }

  function renderRecent() {
    const block = $("#recentBlock");
    const chips = $("#recentChips");
    if (!block || !chips) return;
    state.recent = store.get(LS.recent, []);
    if (!state.recent.length) { block.hidden = true; return; }
    block.hidden = false;
    chips.innerHTML = state.recent.map((q) =>
      `<button class="chip" data-recent="${esc(q)}">${icon("clock")} ${esc(q)}</button>`
    ).join("");
  }

  function renderTrending() {
    const wrap = $("#trendingChips");
    if (!wrap) return;
    let items = DEMO.slice(0, 6);
    if (state.home) {
      const rows = state.home.rows || [];
      items = rows.flatMap((row) => row.items || []).filter((i) => i.poster).slice(0, 8);
      if (!items.length && rows[0]) items = (rows[0].items || []).slice(0, 8);
    }
    wrap.innerHTML = items.map((item) => `
      <button class="trend-card" data-recent="${esc(item.title)}" title="${esc(item.title)}">
        <span class="trend-thumb">
          <img src="${item.poster ? esc(proxyImage(item.poster, 160)) : esc(posterFallback(item.title))}"
               alt="${esc(item.title)}" loading="lazy"
               onerror="this.src='${esc(posterFallback(item.title))}'">
        </span>
        <span class="trend-name">${esc(item.title)}</span>
      </button>`).join("");
  }

  function pushRecent(query) {
    if (!query) return;
    state.recent = [query, ...state.recent.filter((q) => q !== query)].slice(0, 6);
    store.set(LS.recent, state.recent);
    renderRecent();
  }

  function debounceSearch(value) {
    clearTimeout(state.search.timer);
    const q = String(value || "").trim();
    if (normaliseText(q) !== normaliseText(state.search.query)) {
      // New text: drop results from the previous query so nothing stale shows.
      state.search.server = [];
      state.search.results = [];
      state.search.degraded = false;
    }
    state.search.query = q;
    updateSearchChrome();
    // Instant local pass: matches from what's already on the device appear at once.
    if (state.search.query) {
      state.search.local = localSearch(state.search.query, "all");
      applySearchView(true);
    }
    state.search.timer = setTimeout(() => runSearch(value), 240);
  }

  function normaliseText(value) {
    return String(value == null ? "" : value)
      .toLowerCase()
      .replace(/[أإآٱ]/g, "ا")
      .replace(/ى/g, "ي")
      .replace(/ة/g, "ه")
      .replace(/[\u064B-\u0652\u0640]/g, "");
  }

  function formatMs(ms) {
    if (!ms || ms < 0) return "";
    if (ms < 1000) return `${Math.max(1, Math.round(ms))} ms`;
    return `${(ms / 1000).toFixed(1)}s`;
  }

  function searchPool() {
    const pool = new Map();
    const add = (item) => {
      if (!item || !item.id) return;
      const key = String(item.id);
      if (!pool.has(key)) pool.set(key, item);
    };
    if (state.home) {
      (state.home.hero || []).forEach(add);
      (state.home.rows || []).forEach((row) => (row.items || []).forEach(add));
    }
    state.registry.forEach((item, key) => {
      if (!pool.has(String(key))) pool.set(String(key), item);
    });
    return Array.from(pool.values());
  }

  function matchesMode(item, mode) {
    if (mode === "movie") return !isSeries(item);
    if (mode === "series") return isSeries(item);
    return true;
  }

  function searchScore(item, needle) {
    const title = normaliseText(item.title);
    if (title === needle) return 0;
    if (title.startsWith(needle)) return 1;
    if (title.includes(needle)) return 2;
    const raw = normaliseText(item.rawTitle);
    if (raw.startsWith(needle)) return 3;
    if (raw.includes(needle)) return 4;
    return 5;
  }

  function localSearch(query, mode) {
    const needle = normaliseText(query);
    if (!needle) return [];
    const tokens = needle.split(/\s+/).filter(Boolean);
    return searchPool()
      .filter((item) => {
        if (!matchesMode(item, mode)) return false;
        const hay = normaliseText([
          item.title, item.rawTitle, (item.genres || []).join(" "),
          item.year, item.quality,
        ].join(" "));
        return tokens.every((token) => hay.includes(token));
      })
      .sort((a, b) => searchScore(a, needle) - searchScore(b, needle) ||
        (b.rating || 0) - (a.rating || 0))
      .slice(0, 30);
  }

  function updateSearchChrome() {
    const q = state.search.query;
    if ($("#searchClear")) $("#searchClear").hidden = !q;
    if ($("#searchFilters")) $("#searchFilters").hidden = !q;
    if ($("#searchMic")) $("#searchMic").hidden = !state.search.speech;
  }

  function mergedResults() {
    const merged = new Map();
    (state.search.local || []).forEach((item) => merged.set(String(item.id), item));
    (state.search.server || []).forEach((item) => merged.set(String(item.id), item));
    const needle = normaliseText(state.search.query);
    return Array.from(merged.values())
      .filter((item) => matchesMode(item, state.search.mode))
      .sort((a, b) => searchScore(a, needle) - searchScore(b, needle) ||
        (b.rating || 0) - (a.rating || 0));
  }

  function applySearchView(instant) {
    const q = state.search.query;
    const grid = $("#searchGrid");
    if (!grid) return;
    if (!q) {
      grid.innerHTML = "";
      $("#searchResults").hidden = true;
      $("#searchIdle").hidden = false;
      $("#searchCount").textContent = "";
      $("#searchTiming").textContent = "";
      return;
    }
    const items = mergedResults();
    state.search.results = items;
    register(items);
    const pending = instant && !state.search.server.length && !items.length;
    $("#searchIdle").hidden = true;
    $("#searchResults").hidden = false;
    $("#searchEmpty").hidden = items.length > 0 || pending;
    $("#searchDegraded").hidden = !state.search.degraded || items.length > 0;

    grid.className = "search-list";
    grid.innerHTML = items.length
      ? items.map((item) => searchRowHTML(item, q)).join("")
      : (pending ? skeletonSearchRows(5) : "");
    $$("#searchGrid .search-item:not(.skeleton-card)").forEach((row) => row.classList.add("card-in"));
    wireImages(grid);

    const unit = state.search.mode === "movie" ? t("meta.movie")
      : state.search.mode === "series" ? t("meta.series") : t("count.results");
    $("#searchCount").textContent = items.length ? `${items.length} ${unit}` : "";

    if (instant) {
      $("#searchTiming").textContent = state.lang === "ar" ? "بحث فوري" : "instant";
    }
  }

  async function runSearch(query) {
    const q = String(query || "").trim();
    state.search.query = q;
    updateSearchChrome();
    if (!q) {
      state.search.results = [];
      state.search.local = [];
      state.search.server = [];
      state.search.degraded = false;
      applySearchView(false);
      return;
    }

    if (state.search.ctrl) state.search.ctrl.abort();
    const key = normaliseText(q);
    const cached = state.search.cache.get(key);
    if (cached) {
      state.search.server = cached;
      state.search.degraded = false;
      applySearchView(false);
      return;
    }

    // Serve local matches immediately, then refine with the live API.
    state.search.local = localSearch(q, "all");
    applySearchView(true);

    const ctrl = new AbortController();
    state.search.ctrl = ctrl;
    const started = performance.now();
    $("#searchSpinner").hidden = false;

    try {
      // Try internal search first
      let items = [];
      let degraded = false;
      try {
        const data = await apiGet({ route: "search", q }, { signal: ctrl.signal, timeout: 12000 });
        if (state.search.query !== q) return;
        items = Array.isArray(data.items) ? data.items : [];
        degraded = !!data.degraded;
      } catch (e) {
        degraded = true;
      }

      // Fallback to MySeed search for better Arabic/real results
      if (!items.length) {
        try {
          const msType = state.search.mode === 'series' ? 'series' : 'movie';
          const ms = await MYSEED.search(msType, q);
          if (Array.isArray(ms) && ms.length) {
            items = ms.map((it) => ({
              id: it.id,
              title: it.title,
              poster: it.poster || FALLBACK_POSTER,
              year: it.year || "",
              type: it.type || msType,
              quality: "",
              rating: 0,
              genres: [],
              story: it.story || "",
              realid: it.id,
            }));
            degraded = false;
          }
        } catch (e) {
          // ignore
        }
      }

      if (state.search.query !== q) return;
      state.search.server = items;
      state.search.degraded = degraded && !items.length;
      register(items);
      if (state.search.cache.size > 40) state.search.cache.clear();
      state.search.cache.set(key, items);
      applySearchView(false);
      $("#searchTiming").textContent = formatMs(performance.now() - started);
      if (items.length) pushRecent(q);
    } catch (err) {
      if (err.name === "AbortError" || state.search.query !== q) return;
      state.search.degraded = true;
      if (!state.search.local.length) state.search.local = localSearch(q, "all");
      applySearchView(false);
      $("#searchTiming").textContent = "";
      if (!state.search.results.length) {
        $("#searchGrid").innerHTML = "";
        $("#searchEmpty").hidden = false;
      }
    } finally {
      if (state.search.query === q) $("#searchSpinner").hidden = true;
    }
  }

  /* ---------------------------------------------------------------
     My list
  --------------------------------------------------------------- */
  function renderMyList() {
    const grid = $("#listGrid");
    const empty = $("#listEmpty");
    const wrap = $("#continueWrap");
    if (!grid) return;
    state.list = store.get(LS.list, state.list);
    register(state.list);
    grid.innerHTML = state.list.length ? cardsHTML(state.list) : "";
    wireImages(grid);
    empty.hidden = state.list.length > 0;
    $("#clearList").hidden = state.list.length === 0;

    const progress = (store.get(LS.progress, []) || []).filter((p) => p.duration);
    if (progress.length && wrap) {
      wrap.hidden = false;
      $("#continueTrack").innerHTML = progress.map((p) => {
        const percent = clamp((p.time / p.duration) * 100, 2, 98);
        const mins = Math.max(0, Math.round((p.duration - p.time) / 60));
        return `
          <button class="continue-card" data-continue="${esc(p.id)}">
            <img src="${p.poster ? esc(proxyImage(p.poster, 140)) : esc(posterFallback(p.title))}" alt="" loading="lazy"
                 onerror="this.src='${esc(posterFallback(p.title))}'">
            <div class="continue-info">
              <strong>${esc(p.title)}</strong>
              <span>${mins ? (state.lang === "ar" ? `باقي ${mins} دقيقة` : `${mins} min left`) : (state.lang === "ar" ? "أكمل المشاهدة" : "Resume")}</span>
              <div class="continue-bar"><i style="width:${percent}%"></i></div>
            </div>
          </button>`;
      }).join("");
    } else if (wrap) {
      wrap.hidden = true;
    }
  }

  /* ---------------------------------------------------------------
     Navigation
  --------------------------------------------------------------- */
  function setNav(nav, { scroll = true } = {}) {
    state.nav = nav;
    $$("[data-nav]").forEach((el) => el.classList.toggle("is-active", el.dataset.nav === nav));
    $$(".mnav[data-nav]").forEach((el) => el.classList.toggle("is-active", el.dataset.nav === nav));
    $$(".navlink[data-nav]").forEach((el) => el.classList.toggle("is-active", el.dataset.nav === nav));

    if (nav === "list") {
      $("#myList").hidden = false;
      renderMyList();
      setNavTarget("#myList", scroll);
      return;
    }
    $("#myList").hidden = true;
    if (nav === "home") {
      if (scroll) window.scrollTo({ top: 0, behavior: "smooth" });
      return;
    }
    if (nav === "movies") return applyFilters({ type: "movie", category: "" }, { scroll });
    if (nav === "series") return applyFilters({ type: "series", category: "" }, { scroll });
    if (nav === "browse") return setNavTarget("#browse", scroll);
  }

  function setNavTarget(selector, scroll) {
    if (!scroll) return;
    const target = $(selector);
    if (!target) return;
    const top = target.getBoundingClientRect().top + window.scrollY - 82;
    window.scrollTo({ top, behavior: "smooth" });
  }

  /* ---------------------------------------------------------------
     Language & accent
  --------------------------------------------------------------- */
  function applyLang(lang) {
    state.lang = lang === "en" ? "en" : "ar";
    store.set(LS.lang, state.lang);
    const html = document.documentElement;
    html.lang = state.lang;
    html.dir = state.lang === "ar" ? "rtl" : "ltr";
    $$("[data-i18n]").forEach((node) => {
      const key = node.dataset.i18n;
      const value = I18N[state.lang][key];
      if (value) node.textContent = value;
    });
    $$("[data-i18n-ph]").forEach((node) => {
      const value = I18N[state.lang][node.dataset.i18nPh];
      if (value) node.setAttribute("placeholder", value);
    });
    const label = $("#langLabel");
    if (label) label.textContent = state.lang === "ar" ? "EN" : "AR";
    if (state.home) {
      renderRows(state.home.rows || []);
      renderChips(state.home.categories || []);
      renderTop10((state.home.rows && state.home.rows[0] ? state.home.rows[0].items : state.hero.items).slice(0, 10));
      if (state.hero.items.length) renderHero(state.hero.index);
      $("#browseTitle").innerHTML = `${state.filters.category ? esc(state.filters.category) : (state.filters.type === "series" ? (state.lang === "ar" ? "مسلسلات" : "Series") : state.filters.type === "movie" ? (state.lang === "ar" ? "أفلام" : "Movies") : (state.lang === "ar" ? "اكتشف العالم" : "Explore the world"))}<span class="title-dot">.</span>`;
      loadGrid({ reset: true });
      if (state.nav === "list") renderMyList();
    }
    applyFiltersLabelsOnly();
  }

  function applyFiltersLabelsOnly() {
    const select = $("#categorySelect");
    if (!select) return;
    if (select.options.length && select.options[0].value === "") {
      select.options[0].textContent = state.lang === "ar" ? "كل التصنيفات" : "All categories";
    }
  }

  const ACCENTS = ["gold", "royal", "ember", "ice"];
  function cycleAccent() {
    const idx = ACCENTS.indexOf(state.accent);
    state.accent = ACCENTS[(idx + 1) % ACCENTS.length];
    document.documentElement.dataset.accent = state.accent;
    store.set(LS.accent, state.accent);
    toast(t("toast.accent") + t(`acc.${state.accent}`), "info", "palette");
  }

  function populateCategories(categories) {
    const select = $("#categorySelect");
    if (!select) return;
    select.innerHTML = `<option value="">${state.lang === "ar" ? "كل التصنيفات" : "All categories"}</option>` +
      categories.map((c) => `<option value="${esc(c.name)}">${esc(c.name)}</option>`).join("");
    select.value = state.filters.category;
  }

  /* ---------------------------------------------------------------
     Event wiring
  --------------------------------------------------------------- */
  function wireEvents() {
    document.addEventListener("click", (event) => {
      const saveBtn = event.target.closest(".card-save, .search-save");
      if (saveBtn) {
        event.preventDefault();
        event.stopPropagation();
        toggleSave(saveBtn.dataset.save);
        return;
      }

      const openEl = event.target.closest("[data-open]");
      if (openEl) {
        event.preventDefault();
        if (!$("#searchOverlay").hidden) closeSearch();
        openDetail(openEl.dataset.open);
        return;
      }

      const chip = event.target.closest(".chip[data-chip]");
      if (chip) {
        const value = chip.dataset.chip;
        if (value === "__movies") applyFilters({ type: "movie", category: "" });
        else if (value === "__series") applyFilters({ type: "series", category: "" });
        else if (value === "") applyFilters({ type: "all", category: "" });
        else applyFilters({ type: "all", category: value });
        setNav("browse", { scroll: false });
        return;
      }

      const seg = event.target.closest(".seg[data-type]");
      if (seg) {
        applyFilters({ type: seg.dataset.type });
        setNav("browse", { scroll: false });
        return;
      }

      const navBtn = event.target.closest("[data-nav]");
      if (navBtn) {
        event.preventDefault();
        setNav(navBtn.dataset.nav);
        return;
      }

      const scrollBtn = event.target.closest("[data-scroll]");
      if (scrollBtn) {
        const rail = scrollBtn.closest(".rail");
        const scroller = rail && rail.querySelector(".rail-scroller");
        if (scroller) {
          const rtl = getComputedStyle(scroller).direction === "rtl";
          const forward = scrollBtn.dataset.scroll === "next";
          const amount = Math.min(scroller.clientWidth * 0.85, 820);
          scroller.scrollBy({ left: amount * (forward ? (rtl ? -1 : 1) : (rtl ? 1 : -1)), behavior: "smooth" });
        }
        return;
      }

      const rowMore = event.target.closest("[data-row-more]");
      if (rowMore) {
        openRow(rowMore.dataset.rowMore);
        return;
      }

      const heroDot = event.target.closest("[data-hero-dot]");
      if (heroDot) {
        const i = Number(heroDot.dataset.heroDot);
        state.hero.index = i;
        renderHero(i);
        startHeroTimer();
        return;
      }

      const seasonBtn = event.target.closest("[data-season]");
      if (seasonBtn) {
        loadSeason(Number(seasonBtn.dataset.season));
        return;
      }

      const epBtn = event.target.closest("[data-open-ep]");
      if (epBtn) {
        const ep = state.registry.get(String(epBtn.dataset.openEp));
        if (ep) {
          $$(".episode").forEach((n) => n.classList.toggle("is-active", n === epBtn));
          playItem(ep);
        }
        return;
      }

      const continueBtn = event.target.closest("[data-continue]");
      if (continueBtn) {
        const item = state.registry.get(String(continueBtn.dataset.continue))
          || state.list.find((x) => String(x.id) === String(continueBtn.dataset.continue));
        if (item) {
          register([item]);
          openDetail(item.id);
        }
        return;
      }

      const typeBtn = event.target.closest("[data-search-type]");
      if (typeBtn) {
        state.search.mode = typeBtn.dataset.searchType || "all";
        $$("[data-search-type]").forEach((btn) => btn.classList.toggle("is-active", btn === typeBtn));
        applySearchView(!state.search.server.length);
        return;
      }

      const recent = event.target.closest("[data-recent]");
      if (recent) {
        const q = recent.dataset.recent;
        $("#searchInput").value = q;
        runSearch(q);
        return;
      }

      if (event.target.closest("#searchClear")) {
        $("#searchInput").value = "";
        state.search.mode = "all";
        $$("[data-search-type]").forEach((btn) => btn.classList.toggle("is-active", btn.dataset.searchType === "all"));
        runSearch("");
        $("#searchInput").focus();
        return;
      }

      if (event.target.closest("#clearRecent")) {
        state.recent = [];
        store.set(LS.recent, []);
        renderRecent();
        return;
      }
    });

    $("#heroPrev").addEventListener("click", () => goHero(-1));
    $("#heroNext").addEventListener("click", () => goHero(1));
    $("#hero").addEventListener("mouseenter", () => clearInterval(state.hero.timer));
    $("#hero").addEventListener("mouseleave", startHeroTimer);

    $("#heroPlay").addEventListener("click", () => {
      const item = heroCurrent();
      if (!item) return;
      if (isSeries(item) || (state.home && state.home.demo)) openDetail(item.id);
      else playItem(item);
    });
    $("#heroInfo").addEventListener("click", () => {
      const item = heroCurrent();
      if (item) openDetail(item.id);
    });
    $("#heroAdd").addEventListener("click", () => {
      const item = heroCurrent();
      if (!item) return;
      toggleSave(item.id);
      renderHero(state.hero.index);
    });

    $("#heroPosterFrame").addEventListener("click", () => {
      const id = $("#heroPosterFrame").dataset.id;
      if (id) openDetail(id);
    });

    // Search open buttons
    $$(".search-open").forEach((btn) => btn.addEventListener("click", openSearch));
    $("#mSearch").addEventListener("click", openSearch);
    $(".search-close").addEventListener("click", closeSearch);
    $("#searchInput").addEventListener("input", (event) => debounceSearch(event.target.value));
    $("#searchInput").addEventListener("keydown", (event) => {
      if (event.key === "Enter") {
        event.preventDefault();
        const first = state.search.results[0];
        if (first) {
          pushRecent(state.search.query);
          openDetail(first.id);
        }
      }
      if (event.key === "Escape") closeSearch();
    });

    // Voice search (Web Speech API, when the browser has it)
    const Speech = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (Speech) {
      state.search.speech = new Speech();
      state.search.speech.lang = state.lang === "ar" ? "ar-EG" : "en-US";
      state.search.speech.interimResults = false;
      state.search.speech.maxAlternatives = 1;
      state.search.speech.onresult = (event) => {
        const said = event.results && event.results[0] && event.results[0][0]
          ? event.results[0][0].transcript.trim() : "";
        if (said) {
          $("#searchInput").value = said;
          pushRecent(said);
          runSearch(said);
        }
      };
      state.search.speech.onend = () => $("#searchMic").classList.remove("is-listening");
      state.search.speech.onerror = () => {
        $("#searchMic").classList.remove("is-listening");
        toast(state.lang === "ar" ? "تعذّر التقاط الصوت" : "Could not catch the voice", "info", "mic");
      };
      $("#searchMic").addEventListener("click", () => {
        try {
          $("#searchMic").classList.add("is-listening");
          state.search.speech.start();
        } catch {
          $("#searchMic").classList.remove("is-listening");
        }
      });
    }

    // Surprise me
    $("#randomBtn").addEventListener("click", () => {
      const pool = searchPool();
      if (!pool.length) { toast(t("toast.demo"), "info", "info"); return; }
      const pick = pool[Math.floor(Math.random() * pool.length)];
      openDetail(pick.id);
    });

    // Detail
    $$("[data-close-detail]").forEach((btn) => btn.addEventListener("click", closeDetail));
    $("#detailOverlay").addEventListener("click", (event) => {
      if (event.target === $("#detailOverlay")) closeDetail();
    });
    $("#detailAdd").addEventListener("click", () => {
      if (state.detail.item) {
        toggleSave(state.detail.item.id);
        fillDetail(state.detail.item);
      }
    });
    $("#detailShare").addEventListener("click", () => {
      const id = $("#detailShare").dataset.id;
      if (id) shareItem(id);
    });
    $("#detailPlay").addEventListener("click", async () => {
      const item = state.detail.item;
      if (!item) return;
      if (item.demo) { toast(t("toast.demo"), "info", "info"); return; }
      if (state.detail.seasons.length && !state.detail.episodes.length) {
        await loadSeason(0);
      }
      const target = detailPlayTarget() || item;
      if (target) playItem(target);
    });
    $("#playFirstEpisode").addEventListener("click", async () => {
      if (state.detail.seasons.length && !state.detail.episodes.length) await loadSeason(0);
      const target = detailPlayTarget() || state.detail.item;
      if (target) playItem(target);
    });

    // Player
    $$("[data-close-player]").forEach((btn) => btn.addEventListener("click", closePlayer));
    $("#playerOverlay").addEventListener("click", (event) => {
      if (event.target === $("#playerOverlay")) closePlayer();
    });
    $("#playerRetry").addEventListener("click", () => {
      if (state.player.item) playItem(state.player.item);
    });
    $("#playerCopy").addEventListener("click", async () => {
      const url = state.player.url;
      if (!url) return;
      try {
        await navigator.clipboard.writeText(url);
        toast(t("toast.copied"), "success", "copy");
      } catch { toast(t("toast.copyFail"), "error", "info"); }
    });
    $("#playerDownload").addEventListener("click", () => {
      if (state.player.proxied) window.open(state.player.proxied, "_blank", "noopener");
    });

    // filters
    $("#categorySelect").addEventListener("change", (event) => {
      applyFilters({ category: event.target.value || "" });
    });
    $("#sortSelect").addEventListener("change", (event) => {
      applyFilters({ sort: event.target.value }, { scroll: false });
    });
    $("#loadMore").addEventListener("click", () => loadGrid());
    $("#backTop").addEventListener("click", () => window.scrollTo({ top: 0, behavior: "smooth" }));

    $("#langBtn").addEventListener("click", () => applyLang(state.lang === "ar" ? "en" : "ar"));
    $("#settingsBtn").addEventListener("click", openSettings);
    $("#settingsClose").addEventListener("click", closeSettings);
    $("#settingsOverlay").addEventListener("click", (e) => { if (e.target === $("#settingsOverlay")) closeSettings(); });
    $$(".theme-choice").forEach((b) => b.addEventListener("click", () => setTheme(b.dataset.themeChoice)));

    const listBtn = $(".list-open");
    if (listBtn) listBtn.addEventListener("click", () => setNav("list"));
    $("#clearList").addEventListener("click", () => {
      if (!state.list.length) { toast(t("toast.listEmpty"), "info", "bookmark"); return; }
      if (window.confirm(state.lang === "ar" ? "هل تريد إفراغ قائمتك بالكامل؟" : "Clear your entire list?")) {
        state.list = [];
        store.set(LS.list, []);
        updateListCount();
        persistList();
      }
    });

    // Footer info actions
    $$("[data-action]").forEach((btn) => btn.addEventListener("click", () => {
      const messages = {
        about: state.lang === "ar"
          ? "نوفا سينما — واجهة سينمائية أسطورية صُنعت بشغف بواسطة Nova AI: أفلام، مسلسلات، أنمي، بحث فوري، ومشغل فاخر."
          : "NOVA CINEMA — a cinematic experience crafted by Nova AI: movies, series, anime, instant search and a premium player.",
        faq: state.lang === "ar"
          ? "كيف أشاهد؟ اختر عملاً ثم اضغط مشاهدة. ولحفظ ما يعجبك اضغط أيقونة الحفظ على البطاقة."
          : "How to watch? Open any title and press Watch. Tap the save icon to keep titles in your list.",
        contact: state.lang === "ar"
          ? "تواصل مع المطور Nova AI على يوتيوب: youtube.com/Nova AI"
          : "Reach the developer Nova AI on YouTube: youtube.com/Nova AI",
        dmca: state.lang === "ar"
          ? "نوفا سينما لا يستضيف أي محتوى؛ تعود جميع المواد لمصادرها الأصلية. لأي طلب حقوق تواصل مع المطور."
          : "NOVA CINEMA hosts no content; all media belongs to its original sources. For rights requests, contact the developer.",
      };
      toast(messages[btn.dataset.action] || "", "info", "info");
    }));

    // keyboard
    document.addEventListener("keydown", (event) => {
      const tag = (event.target.tagName || "").toLowerCase();
      const typing = tag === "input" || tag === "textarea" || tag === "select" || event.target.isContentEditable;

      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        openSearch();
        return;
      }
      if (event.key === "/" && !typing) {
        event.preventDefault();
        openSearch();
        return;
      }
      if (event.key === "Escape") {
        if (!$("#searchOverlay").hidden) return closeSearch();
        if (!$("#playerOverlay").hidden) return closePlayer();
        if (!$("#detailOverlay").hidden) return closeDetail();
        return;
      }
      if (!typing && !$("#hero").hidden) {
        if (event.key === "ArrowLeft" && state.lang === "ar") goHero(1);
        else if (event.key === "ArrowRight" && state.lang === "ar") goHero(-1);
        else if (event.key === "ArrowRight") goHero(1);
        else if (event.key === "ArrowLeft") goHero(-1);
      }
    });

    // infinite scroll + chrome
    if ("IntersectionObserver" in window) {
      const sentinel = $("#gridSentinel");
      const io = new IntersectionObserver((entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting && state.grid.hasMore && !state.grid.loading && state.nav !== "list") {
            loadGrid();
          }
        });
      }, { rootMargin: "600px 0px" });
      io.observe(sentinel);
    }

    const topbar = $("#topbar");
    const backTop = $("#backTop");
    const onScroll = () => {
      const y = window.scrollY;
      topbar.classList.toggle("is-stuck", y > 40);
      backTop.classList.toggle("is-visible", y > 720);
    };
    window.addEventListener("scroll", onScroll, { passive: true });
    onScroll();

    document.addEventListener("visibilitychange", () => {
      if (document.hidden) clearInterval(state.hero.timer);
      else startHeroTimer();
    });

    // drag to scroll rails
    document.addEventListener("pointerdown", (event) => {
      const scroller = event.target.closest(".rail-scroller, .top10-track");
      if (!scroller || event.pointerType === "touch") return;
      let startX = event.clientX;
      let startLeft = scroller.scrollLeft;
      let moved = false;
      const move = (e) => {
        const dx = e.clientX - startX;
        if (Math.abs(dx) > 6) {
          moved = true;
          scroller.scrollLeft = startLeft - dx * (document.documentElement.dir === "rtl" ? -1 : 1);
        }
      };
      const up = () => {
        scroller.removeEventListener("pointermove", move);
        window.removeEventListener("pointerup", up);
        if (moved) scroller.dataset.dragged = "1";
        setTimeout(() => delete scroller.dataset.dragged, 60);
      };
      scroller.addEventListener("pointermove", move);
      window.addEventListener("pointerup", up);
    });

    document.addEventListener("click", (event) => {
      const scroller = event.target.closest(".rail-scroller, .top10-track");
      if (scroller && scroller.dataset.dragged === "1") {
        event.preventDefault();
        event.stopPropagation();
      }
    }, true);

    // keyboard activation for cards
    document.addEventListener("keydown", (event) => {
      if (event.key !== "Enter" && event.key !== " ") return;
      const card = event.target.closest(".card[data-open]");
      if (card) {
        event.preventDefault();
        openDetail(card.dataset.open);
      }
    });
  }

  /* ---------------------------------------------------------------
     Boot
  --------------------------------------------------------------- */
  async function boot() {
    document.documentElement.dataset.accent = state.accent || "gold";
    applyLang(state.lang);
    updateListCount();
    wireEvents();
    $("#year").textContent = String(new Date().getFullYear());

    // initial skeleton
    $("#grid").innerHTML = skeletonCards(12);
    $("#browseTitle").innerHTML = `اكتشف العالم<span class="title-dot">.</span>`;

    try {
      const data = await apiGet({ route: "home" }, { timeout: 26000 });
      if (!data.hero || !data.rows) throw new Error("bad payload");
      renderHome(data);
      populateCategories(data.categories || []);
      if ("requestIdleCallback" in window) {
        requestIdleCallback(() => hydrateCatalogue(), { timeout: 5000 });
      } else {
        setTimeout(hydrateCatalogue, 3000);
      }
    } catch (err) {
      try {
        // Fallback: build home from MySeed
        const [movies, series] = await Promise.all([
          MYSEED.search('movie','2024').catch(()=>[]),
          MYSEED.search('series','2024').catch(()=>[])
        ]);
        const mapItem = (it) => ({ id: it.id, title: it.title, poster: it.poster || FALLBACK_POSTER, year: it.year||'', type: it.type||'movie', quality:'', rating:0, genres:[], story:'', realid: it.id });
        const m = Array.isArray(movies)?movies.map(mapItem):[];
        const s = Array.isArray(series)?series.map(mapItem):[];
        const hero = (m[0]||s[0]||DEMO[0]);
        const home = { hero:[hero, ...(m.slice(1,5))], rows:[
          {id:'latest', title:'أحدث الإضافات', items:[...m.slice(0,12), ...s.slice(0,6)]},
          {id:'movies', title:'أفلام مختارة', items:m.slice(0,12)},
          {id:'series', title:'مسلسلات مختارة', items:s.slice(0,12)},
        ], categories:[] };
        renderHome(home);
        populateCategories([]);
        toast('تم تحميل المحتوى من MySeed', 'info', 'info');
      } catch(e2) {
        renderHome(demoHome());
        populateCategories(demoHome().categories);
        toast(t("toast.demo"), "info", "info");
      }
    }

    // browse first page once home is known
    await loadGrid({ reset: true });

    // deep links
    const params = new URLSearchParams(location.search);
    const id = params.get("id");
    if (id) {
      setTimeout(() => openDetail(id), 300);
    }

    // MySeed search integration
    async function myseedSearch(q, type = "movie") {
      if (!q) return;
      try {
        const data = await MYSEED.search(type, q);
        if (!data || !Array.isArray(data)) return;
        // Convert MySeed format to Nova format
        const items = data.map((it) => ({
          id: it.id,
          title: it.title,
          poster: it.poster,
          year: it.year,
          type: it.type,
          quality: "",
          rating: 0,
          genres: [],
          story: "",
          realid: it.id,
        }));
        state.search.server = items;
        state.search.degraded = false;
        register(items);
        state.search.cache.set(normaliseText(q), items);
        applySearchView(false);
      } catch (err) {
        state.search.degraded = true;
        applySearchView(false);
      }
    }

    // MySeed resolve integration
    async function myseedResolve(url) {
      try {
        const res = await MYSEED.resolve(url);
        if (!res.ok || !res.url) return null;
        return res.url;
      } catch (err) {
        return null;
      }
    }

    // Wire MySeed search button if exists
    const myseedSearchBtn = document.querySelector('.myseed-search-btn');
    if (myseedSearchBtn) {
      myseedSearchBtn.addEventListener('click', () => {
        const q = $("#searchInput").value.trim();
        if (q) {
          myseedSearch(q, "movie");
        }
      });
    }

    // PWA
    if ("serviceWorker" in navigator && location.protocol === "https:") {
      navigator.serviceWorker.register("/sw.js").catch(() => {});
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})();
