const TOOL_LANGUAGE_KEY = "meetingmemo.toolLanguage";

const LEGAL_TEXT = {
  en: {
    htmlLang: "en",
    pageLanguageLabel: "Page language",
  },
  de: {
    htmlLang: "de",
    pageLanguageLabel: "Seitensprache",
  },
};

function selectedLegalLanguage() {
  const params = new URLSearchParams(window.location.search);
  const fromQuery = params.get("lang");
  const fromStorage = localStorage.getItem(TOOL_LANGUAGE_KEY);
  const value = LEGAL_TEXT[fromQuery] ? fromQuery : fromStorage;
  return LEGAL_TEXT[value] ? value : "en";
}

function applyLegalLanguage(lang) {
  const selected = LEGAL_TEXT[lang] ? lang : "en";
  document.documentElement.lang = LEGAL_TEXT[selected].htmlLang;
  document.querySelectorAll("[data-legal-language]").forEach((section) => {
    section.hidden = section.dataset.legalLanguage !== selected;
  });
  document.querySelectorAll("[data-tool-language]").forEach((button) => {
    const active = button.dataset.toolLanguage === selected;
    button.setAttribute("aria-pressed", active ? "true" : "false");
    button.title = LEGAL_TEXT[selected].pageLanguageLabel;
  });
}

const initialLanguage = selectedLegalLanguage();
localStorage.setItem(TOOL_LANGUAGE_KEY, initialLanguage);
applyLegalLanguage(initialLanguage);

document.querySelectorAll("[data-tool-language]").forEach((button) => {
  button.addEventListener("click", () => {
    const lang = LEGAL_TEXT[button.dataset.toolLanguage] ? button.dataset.toolLanguage : "en";
    localStorage.setItem(TOOL_LANGUAGE_KEY, lang);
    applyLegalLanguage(lang);
  });
});
