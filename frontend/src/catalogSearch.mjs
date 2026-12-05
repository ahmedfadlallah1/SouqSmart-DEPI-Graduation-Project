// Normalize Arabic queries locally; the catalog remains the source of product names.
const aliases = [
  ["ابل|ابيل", "apple"], ["ايفون|اي فون", "iphone"], ["ماكس|مكس", "max"],
  ["بروماكس|برو ماكس", "pro max"], ["برو", "pro"], ["بلس", "plus"], ["الترا|اولترا", "ultra"],
  ["سامسونج|سامسونغ", "samsung"], ["جالاكسي|جالاكسى|جالكسي|غالاكسي|غالكسي", "galaxy"],
  ["شاومي|شياومي|زياومي", "xiaomi"], ["ريدمي", "redmi"], ["نوت", "note"],
  ["ريلمي|ريل مي", "realme"], ["اوبو|اوبّو", "oppo"], ["انفينيكس|انفينكس", "infinix"],
  ["هونر", "honor"], ["هواوي", "huawei"], ["فيفو", "vivo"], ["بوكو", "poco"],
  ["لينوفو", "lenovo"], ["ايديا باد|ايدياباد", "ideapad"], ["سليم|سلم", "slim"],
  ["اتش بي|اتشبي", "hp"], ["ديل", "dell"], ["اسوس", "asus"], ["ايسر", "acer"],
  ["سوني", "sony"], ["انكر|انكور", "anker"], ["ساوند كور|ساوندكور", "soundcore"],
  ["جي بي ال|جيبيال", "jbl"], ["تون|تيون", "tune"], ["ساوند بيتس|ساوندبيتس", "soundpeats"],
  ["فور جي|٤ جي", "4g"], ["فايف جي|٥ جي", "5g"],
];

const filler = new Set(["موبايل", "تليفون", "هاتف", "لابتوب", "لاب", "سماعه", "سماعات", "جنيه"]);

function normalize(text) {
  return String(text ?? "").normalize("NFKC").toLowerCase()
    .replace(/[\u0610-\u061a\u0640\u064b-\u065f\u0670]/g, "")
    .replace(/[أإآٱ]/g, "ا").replace(/ى/g, "ي").replace(/ة/g, "ه")
    .replace(/[٠-٩]/g, d => String(d.charCodeAt(0) - 0x660))
    .replace(/[۰-۹]/g, d => String(d.charCodeAt(0) - 0x6f0))
    .replace(/[^\p{L}\p{N}]+/gu, " ").trim();
}

const transliterations = aliases.map(([from, to]) =>
  [new RegExp(`(^| )(${from.split("|").map(normalize).join("|")})(?= |$)`, "gu"), to]);

export function catalogSearchTerms(query) {
  let normalized = normalize(query);
  for (const [pattern, to] of transliterations) normalized = normalized.replace(pattern, `$1${to}`);
  normalized = normalized.replace(/(^| )(ايه|اي|اس|ام|ار|اف)\s*(\d+[a-z]*)(?= |$)/gu,
    (_m, space, letter, digits) => space + ({ايه:"a", اي:"a", اس:"s", ام:"m", ار:"r", اف:"f"})[letter] + digits);
  const terms = normalized ? normalized.split(" ") : [];
  const modelTerms = terms.filter(t => !filler.has(t));
  return modelTerms.length ? modelTerms : terms;
}

export function matchesCatalogSearch(product, terms) {
  const name = normalize(`${product.brand || ""} ${product.name || ""}`);
  const metadata = normalize(`${product.spec_variant || ""} ${product.ram_gb || ""} ${product.storage_gb || ""}`);
  const fields = `${name} ${metadata}`.split(" ");
  return terms.every(term => /^\d+$|^\d+[a-z]+$/.test(term)
    ? fields.includes(term) : name.includes(term) || metadata.includes(term));
}
