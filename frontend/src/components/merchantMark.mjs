// A curated local registry. Add a vetted first-party asset and aliases here;
// never turn a merchant or seller name into a URL.
const merchants = [
  ["aman.png", ["Aman Stores", "Aman Store", "Aman", "أمان ستورز", "أمان ستور", "أمان"]],
  ["jumia.png", ["Jumia", "Jumia Egypt", "Jumia EG", "Jumia.com.eg", "www.jumia.com.eg", "جوميا", "جوميا مصر"]],
  ["noon.ico", ["Noon", "Noon Egypt", "Noon EG", "Noon.com", "www.noon.com", "نون", "نون مصر"]],
  ["amazon.ico", ["Amazon", "Amazon Egypt", "Amazon EG", "Amazon.eg", "www.amazon.eg", "أمازون", "امازون مصر"]],
  ["btech.ico", ["B.TECH", "B Tech", "BTech", "B.TECH Egypt", "بي تك", "بي تك مصر"]],
  ["2b.ico", ["2B", "2B Egypt", "2B.com.eg", "تو بي", "تو بى"]],
  ["dream2000.png", ["Dream 2000", "Dream2000", "Dream 2000 Egypt", "دريم 2000", "دريم ٢٠٠٠", "دريم"]],
  ["compumarts.png", ["Compumarts", "Compu Marts", "Compumarts Egypt", "كمبيومارتس", "كومبيومارتس"]],
  ["tradeline.png", ["Tradeline", "Tradeline Stores", "Tradeline Egypt", "تريد لاين", "تريدلاين"]],
  ["raneen.png", ["Raneen", "Raneen Egypt", "Raneen.com", "رنين"]],
];

function key(name) {
  return name.normalize("NFKC").toLowerCase()
    .replace(/[\p{M}\u061c\u0640\u200e\u200f\u202a-\u202e\u2066-\u2069]/gu, "")
    .replace(/[أإآٱ]/gu, "ا").replace(/ى/gu, "ي")
    .replace(/[\s.()\u2010-\u2015_-]+/gu, "");
}

const assetsByAlias = new Map(merchants.flatMap(([asset, aliases]) => aliases.map(alias => [key(alias), asset])));

export function merchantMark(store) {
  return typeof store === "string" ? assetsByAlias.get(key(store)) ?? null : null;
}
