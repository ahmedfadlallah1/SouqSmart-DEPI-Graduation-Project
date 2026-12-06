import catalogArt from "./components/productMedia.json" with { type: "json" };

const base = import.meta.env?.BASE_URL ?? "/";
const commons = "https://commons.wikimedia.org/wiki/File:";
const ccBySa = "https://creativecommons.org/licenses/by-sa/4.0/";
const cc0 = "https://creativecommons.org/publicdomain/zero/1.0/";
const artByName = new Map(Object.values(catalogArt).map(row => [row.name, row]));

const changes = "Orientation normalized and resized for the gallery; camera metadata removed.";
const changesAr = "تم ضبط اتجاه الصورة وتصغيرها للمعرض، وحذف بيانات الكاميرا.";

function photo(slug, id, author, alt, altAr, zoom, preview, original, options = {}) {
  const [width, height] = zoom;
  const [previewWidth, previewHeight] = preview;
  const [originalWidth, originalHeight] = original;
  return {
    src: base + "product-gallery/" + slug + "-preview." + (options.extension ?? "webp"),
    largeSrc: base + "product-gallery/" + slug + "-zoom." + (options.extension ?? "webp"),
    width, height, previewWidth, previewHeight, originalWidth, originalHeight, alt, altAr,
    illustrative: false, sourceUrl: commons + id, sourceName: author,
    license: "CC BY-SA 4.0", licenseUrl: ccBySa, changes, changesAr, ...options,
  };
}

const laptopNotes = {
  modelNote: "Actual MacBook Air A2681 (13.6-inch). The photo does not verify the finish or the memory/storage of the store offer.",
  modelNoteAr: "صورة حقيقية لجهاز MacBook Air A2681 ‏(١٣٫٦ بوصة). اللون وسعة الرام والتخزين في عرض المتجر مش متأكدين من الصورة.",
};
const phoneNotes = {
  modelNote: "Actual Galaxy A56 5G in a lighter finish; the store offer may be Graphite. The photo does not verify memory or storage.",
  modelNoteAr: "صورة حقيقية لـ Galaxy A56 5G بلون أفتح؛ عرض المتجر ممكن يكون بلون Graphite. الصورة مش دليل على سعة الرام أو التخزين.",
};
const ccBy = "https://creativecommons.org/licenses/by/4.0/";
const redmiNotes = {
  extension: "jpg",
  modelNote: "Actual black Redmi Note 15 4G. Storage capacity isn't visible in the photos.",
  modelNoteAr: "صور حقيقية لـ Redmi Note 15 4G الأسود. سعة التخزين مش باينة في الصور.",
};
const mediaByName = new Map([
  ["Samsung Galaxy A37 5G", [
    photo("a37", "Galaxy_A37_front.jpg", "Maksdroider", "Galaxy A37 5G SM-A376B/DS photographed from the front", "صورة حقيقية لواجهة Galaxy A37 5G SM-A376B/DS", [1350,2400], [428,760], [1741,3095], {
      extension: "jpg", license: "CC BY 4.0", licenseUrl: ccBy,
      modelNote: "Actual Galaxy A37 5G. This front photo does not show the retailer's Graygreen finish or verify the storage.",
      modelNoteAr: "صورة حقيقية لـ Galaxy A37 5G من الأمام. لون النسخة المعروضة وسعة التخزين مش ظاهرين في الصورة.",
    }),
  ]],
  ["Samsung Galaxy A07 4G", [
    photo("a07", "Samsung_Galaxy_A07_2026.jpg", "Captainmorlypogi1959", "Galaxy A07 4G photographed on a Samsung display stand", "صورة حقيقية لـ Galaxy A07 4G على حامل عرض", [1800,2400], [570,760], [6120,8160], {
      extension: "jpg",
      modelNote: "Actual Galaxy A07 4G display unit. The display sign is not the price or color of this retailer's offer.",
      modelNoteAr: "صورة حقيقية لـ Galaxy A07 4G معروض في محل. اللافتة في الصورة مش سعر ولا لون العرض الحالي.",
    }),
  ]],
  ["Xiaomi Redmi Note 15 4G", [
    photo("redmi-back", "REDMI_Note_15_back.jpg", "Maksdroider", "Black Redmi Note 15 4G rear and camera module", "ظهر Redmi Note 15 4G الأسود والكاميرات", [2400,1800], [760,570], [4096,3072], redmiNotes),
    photo("redmi-front", "REDMI_Note_15_front.jpg", "Maksdroider", "Redmi Note 15 4G front and display", "واجهة Redmi Note 15 4G والشاشة", [2400,1800], [760,570], [4096,3072], redmiNotes),
  ]],
  ["Apple MacBook Air M2", [
    photo("macbook-air-m2-keyboard", "MacBook_Air_(A2681)_Interface.jpg", "メイド理世", "MacBook Air M2 A2681 open with keyboard and display", "MacBook Air M2 A2681 مفتوح مع لوحة المفاتيح والشاشة", [2400,1800], [760,570], [4080,3060], laptopNotes),
    photo("macbook-air-m2-lid", "MacBook_Air_(A2681)_front.jpg", "メイド理世", "MacBook Air M2 A2681 top lid", "الغطاء العلوي لـ MacBook Air M2 A2681", [2400,1348], [760,427], [4080,2292], laptopNotes),
    photo("macbook-air-m2-underside", "MacBook_Air_(A2681)_rear.jpg", "メイド理世", "MacBook Air M2 A2681 underside", "السطح السفلي لـ MacBook Air M2 A2681", [2400,1348], [760,427], [4080,2292], laptopNotes),
  ]],
  ["Samsung Galaxy A56 5G", [
    photo("galaxy-a56-back", "SmsnGlxA565gBack2026040500.jpg", "OnionBulb", "Samsung Galaxy A56 5G rear and camera module", "ظهر Samsung Galaxy A56 5G والكاميرات", [1350,2400], [428,760], [2268,4032], phoneNotes),
    photo("galaxy-a56-front", "SmsnGlxA565gFront2026040500.jpg", "OnionBulb", "Samsung Galaxy A56 5G front and screen", "واجهة Samsung Galaxy A56 5G والشاشة", [1350,2400], [428,760], [2268,4032], phoneNotes),
  ]],
  ["Apple iPhone 15", [
    photo("iphone-15-back", "Back_of_iPhone_15.jpg", "ThePhotoGraphIc", "Black iPhone 15 rear and camera module", "ظهر iPhone 15 الأسود والكاميرات", [1800,2400], [570,760], [3024,4032], {
      modelNote: "Actual black iPhone 15. Storage capacity isn't visible in the photo.",
      modelNoteAr: "صورة حقيقية لـ iPhone 15 الأسود. سعة التخزين مش باينة في الصورة.",
    }),
  ]],
  ["Apple AirPods 4", [
    photo("airpods-4", "Airpods_4.jpg", "AppleFans 1", "Apple AirPods 4 in their open white charging case", "سماعات Apple AirPods 4 في العلبة البيضاء المفتوحة", [2342,2400], [741,760], [2685,2752], {
      license: "CC0 1.0", licenseUrl: cc0,
      modelNote: "Actual AirPods 4. The photo does not confirm the noise cancellation feature.",
      modelNoteAr: "صورة حقيقية لـ AirPods 4. الصورة ما بتأكدش ميزة عزل الضوضاء.",
    }),
  ]],
]);

// The catalog's older AirPods Pro 2 reference predates the USB-C hardware revision
// sold by the current listing. Do not carry this Lightning image into the detail gallery.
const omitted = new Set(["Apple AirPods Pro 2"]);

export function getProductGalleryMedia(product) {
  const art = artByName.get(product?.name);
  if (!art || product.brand !== art.brand || product.category !== art.category || omitted.has(art.name)) return [];
  if (art.name === "Apple MacBook Air M2" && product.screen_inches != null && Number(product.screen_inches) !== 13.6) return [];
  if (mediaByName.has(art.name)) return mediaByName.get(art.name);
  // Unlicensed retailer thumbnails stay in the pre-existing catalog only.
  if (!art.file || !["photo", "illustration"].includes(art.kind)) return [];

  const illustrative = art.kind === "illustration";
  const modelNote = art.referenceModel ? "Reference model: " + art.referenceModel :
    !illustrative ? "Model reference photo; the retailer's finish and configuration are not verified from this image." : undefined;
  const modelNoteAr = art.referenceModel ? "الموديل المرجعي: " + art.referenceModel :
    !illustrative ? "صورة مرجعية للموديل؛ الصورة لا تؤكد لون أو مواصفات النسخة المعروضة عند المتجر." : undefined;
  return [{
    src: base + "product-media/" + art.file,
    width: art.width ?? 440, height: art.height ?? 330,
    alt: illustrative ? art.name + " illustration" : art.name,
    altAr: illustrative ? "صورة توضيحية لـ " + art.name : art.name,
    illustrative, sourceUrl: art.source, sourceName: art.author,
    license: art.license, licenseUrl: art.licenseUrl,
    changes: art.author ? "Resized for the catalog." : undefined,
    changesAr: art.author ? "تم تصغير الصورة للكتالوج." : undefined,
    modelNote, modelNoteAr,
  }];
}

export const mediaForProduct = getProductGalleryMedia;
