const Accents = (() => {
  const language = "en-US";
  const storageKey = "zaban-device-voice";
  const sample = "Hello! How was your day? Let's practice English together.";
  const rateKey = "zaban-device-speech-rate";
  const rateOptions = { min: 0.5, max: 1.5, step: 0.05, default: 0.95 };

  function speechRate() {
    try {
      const stored = localStorage.getItem(rateKey);
      const rate = Number(stored);
      return stored !== null && Number.isFinite(rate) && rate >= rateOptions.min && rate <= rateOptions.max ? rate : rateOptions.default;
    } catch (_) { return rateOptions.default; }
  }

  function setSpeechRate(value) {
    const rate = Number(value);
    if (!Number.isFinite(rate) || rate < rateOptions.min || rate > rateOptions.max) return false;
    try { localStorage.setItem(rateKey, String(rate)); return true; } catch (_) { return false; }
  }

  function selection() {
    try { return JSON.parse(localStorage.getItem(storageKey)) || null; } catch (_) { return null; }
  }

  function voicesFor(code = null) {
    if (!("speechSynthesis" in window)) return [];
    return window.speechSynthesis.getVoices().filter((voice) => {
      const lang = (voice.lang || "").replaceAll("_", "-").toLowerCase();
      return code ? lang === code.toLowerCase() : lang === "en" || lang.startsWith("en-");
    });
  }

  function selectedVoice() {
    const saved = selection();
    return voicesFor().find((voice) => saved && voice.voiceURI === saved.uri && voice.name === saved.name && voice.lang === saved.lang) || null;
  }

  function selectVoice(voice) {
    try {
      if (voice) localStorage.setItem(storageKey, JSON.stringify({ uri: voice.voiceURI, name: voice.name, lang: voice.lang }));
      else localStorage.removeItem(storageKey);
      return true;
    } catch (_) { return false; }
  }

  function fallbackVoice(code, excluded) {
    const voices = voicesFor(code).filter((voice) => (!excluded || voice.voiceURI !== excluded.voiceURI || voice.name !== excluded.name) && voice.localService);
    return voices.find((voice) => voice.default) || voices[0] || null;
  }

  function voiceFor(code) {
    if (!("speechSynthesis" in window)) return null;
    const chosen = selectedVoice();
    if (chosen && (navigator.onLine !== false || chosen.localService)) return chosen;
    if (selection()) return fallbackVoice((selection().lang || code).replaceAll("_", "-"), chosen);
    return null;
  }

  function speak(text, code, options = {}) {
    if (!("speechSynthesis" in window)) return false;
    const initial = options.voice || voiceFor(code);
    const play = (voice, retry) => {
      const utterance = new SpeechSynthesisUtterance(text);
      utterance.lang = voice ? voice.lang : code;
      utterance.rate = speechRate();
      if (voice) utterance.voice = voice;
      utterance.onend = () => { if (options.onend) options.onend(); };
      utterance.onerror = (event) => {
        const fallback = retry && !["canceled", "interrupted"].includes(event.error) && fallbackVoice((voice?.lang || code).replaceAll("_", "-"), voice);
        if (fallback) play(fallback, false);
        else if (options.onerror) options.onerror(event);
      };
      window.speechSynthesis.speak(utterance);
    };
    play(initial, options.retry !== false);
    return true;
  }

  return {
    sample,
    rateOptions,
    speechRate,
    setSpeechRate,
    language,
    voiceFor,
    voicesFor,
    selectedVoice,
    hasSelection() { return !!selection(); },
    selectVoice,
    speak,
  };
})();
