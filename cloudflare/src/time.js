// Horário de São Paulo no mesmo formato "ingênuo" (sem fuso) que o app Python
// gravava: "2026-09-27T23:40:12". Internamente usamos um Date cujos campos UTC
// são o relógio de parede de São Paulo.

const SP_FORMAT = new Intl.DateTimeFormat("en-US", {
  timeZone: "America/Sao_Paulo",
  hourCycle: "h23",
  year: "numeric",
  month: "2-digit",
  day: "2-digit",
  hour: "2-digit",
  minute: "2-digit",
  second: "2-digit",
});

// Nos testes automatizados, globalThis.__ATZ_FAKE_NOW__ fixa o relógio (ms UTC).
const realNow = () => (globalThis.__ATZ_FAKE_NOW__ ? new Date(globalThis.__ATZ_FAKE_NOW__) : new Date());

export function nowLocal(now = realNow()) {
  const p = {};
  for (const { type, value } of SP_FORMAT.formatToParts(now)) p[type] = value;
  return new Date(Date.UTC(+p.year, +p.month - 1, +p.day, +p.hour % 24, +p.minute, +p.second));
}

// Equivalente a datetime.now() no servidor do Render (UTC), usado nas notificações.
export function nowServerNaive() {
  return isoSeconds(realNow());
}

export function isoSeconds(d) {
  return d.toISOString().slice(0, 19);
}

export function isoDate(d) {
  return d.toISOString().slice(0, 10);
}

export function addMinutes(d, minutes) {
  return new Date(d.getTime() + minutes * 60000);
}

export function addHours(d, hours) {
  return addMinutes(d, hours * 60);
}

export function addDays(d, days) {
  return addMinutes(d, days * 1440);
}

export function minutesOfDay(d) {
  return d.getUTCHours() * 60 + d.getUTCMinutes() + d.getUTCSeconds() / 60;
}

const pad = (n, w = 2) => String(n).padStart(w, "0");

const WEEKDAYS = ["domingo", "segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado"];
const MONTHS = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"];

// Subconjunto do strftime do Python, com nomes em português.
export function strftime(d, fmt) {
  return fmt.replace(/%([a-zA-Z%])/g, (m, c) => {
    switch (c) {
      case "Y": return String(d.getUTCFullYear());
      case "m": return pad(d.getUTCMonth() + 1);
      case "d": return pad(d.getUTCDate());
      case "H": return pad(d.getUTCHours());
      case "M": return pad(d.getUTCMinutes());
      case "S": return pad(d.getUTCSeconds());
      case "A": return WEEKDAYS[d.getUTCDay()];
      case "a": return WEEKDAYS[d.getUTCDay()].slice(0, 3);
      case "B": return MONTHS[d.getUTCMonth()];
      case "b": return MONTHS[d.getUTCMonth()].slice(0, 3);
      case "%": return "%";
      default: return m;
    }
  });
}

// Objeto que imita um datetime do Python dentro dos templates ({{ agora.strftime(...) }}).
export function pyDatetime(d) {
  return {
    strftime: (fmt) => strftime(d, fmt),
    isoformat: () => isoSeconds(d),
    year: d.getUTCFullYear(),
  };
}

// "HH:MM" ou "HH:MM:SS" -> segundos desde 00:00 (ou null).
export function parseTime(value) {
  const v = String(value || "").trim();
  const m = /^(\d{1,2}):(\d{1,2})(?::(\d{1,2}))?$/.exec(v);
  if (!m) return null;
  const h = +m[1];
  const mi = +m[2];
  const s = m[3] === undefined ? 0 : +m[3];
  if (h > 23 || mi > 59 || s > 59) return null;
  return h * 3600 + mi * 60 + s;
}

export function formatSeconds(total) {
  const t = ((total % 86400) + 86400) % 86400;
  return `${pad(Math.floor(t / 3600))}:${pad(Math.floor((t % 3600) / 60))}:${pad(t % 60)}`;
}
