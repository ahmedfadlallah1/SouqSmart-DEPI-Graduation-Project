# Verified and orderable catalog expansion
Audited December 4, 2026 (Egypt). A product is orderable only when the same seller listing has a verified EGP price and confirmed inventory. Price and stock are kept distinct. All original product IDs and all previously verified prices, seller links and sellers were preserved. The one inventory correction was Dell Inspiron 15 3520: Elghazawy still displays EGP 21,999, but the customer storefront says “Not available” and offers a notification, so the existing price is retained while the offer is excluded from shopping.

| Category | Before | After |
|---|---:|---:|
| phones | 14 / 4 / 3 / 5 / 2 | 20 / 10 / 3 / 5 / 2 |
| laptops | 13 / 4 / 5 / 3 / 1 | 19 / 10 / 5 / 3 / 1 |
| headphones | 13 / 7 / 1 / 3 / 2 | 15 / 10 / 1 / 2 / 2 |

Counts in each cell: total / orderable / price not verified (excluding sold-out) / sold out / verified price but unknown stock. Baseline is the initial live API state, before correcting the Dell stock badge. The final live API contains 54 products and 30 orderable offers. Prices and availability are dated observations, not an inventory feed.

## Offers added or recovered
New SKU records received new IDs. The Lenovo 82XQ00F8ED and AirPods Pro 2 USB‑C were recovered under their original IDs. Original models were left for comparison when stock or the exact edition could not be confirmed. Some retailers' structured availability fields contradicted visible ordering controls; those listings were not used to mark products as available. For a new model the catalog links manufacturer specs and shows its matching sourced photo. Written customer reviews are displayed only where source evidence was found.

| Product | ID | EGP | Seller |
|---|---:|---:|---|
| Lenovo IdeaPad Slim 3 15 | 15 | 35,000 | [B.TECH](https://btech.com/en/p/lenovo-ideapadslim3-laptop-amd5-7520u-512gb-ssd-8gb-15-w11-grey) |
| HP Victus 15-fa2035nia | 681 | 46,666 | [Compumarts](https://www.compumarts.com/products/hp-victus-15-fa2035nia-core-i5-13420h-rtx-3050-6gb-8gb-ram-512gb-ssd-15-6-fhd-144hz-silver) |
| Lenovo IdeaPad Slim 3 15IRU8 | 682 | 25,375 | [Compumarts](https://www.compumarts.com/products/lenovo-ideapad-slim-3-15iru8-82x700bvps-egypt) |
| HP Laptop 15-fd0531nia | 683 | 22,222 | [Compumarts](https://www.compumarts.com/products/products-hp-15-fd0531nia-laptop-i3-1315u-4gb-256gb-ssd-egypt) |
| Lenovo IdeaPad Slim 3 15IRH10 | 684 | 45,555 | [Compumarts](https://www.compumarts.com/products/lenovo-ideapad-slim-3-15irh10-83k100f0ed-i7-13620h-16gb-512gb-luna-grey) |
| ASUS Vivobook 15 X1504MA-BQL855W | 685 | 35,999 | [2B Egypt](https://2b.com.eg/en/asus-vivobook-15-x1504ma-bql855w-laptop-intelr-coretm-5-320-8gb-512gb-ssd-intelr-graphics-15-6-fhd-60hz-win11-cool-silver.html) |
| Xiaomi Redmi Note 15 4G | 686 | 17,980 | [Jumia Egypt](https://www.jumia.com.eg/ar/xiaomi-redmi-note-15-4g-256gb8gb-black-134217474.html) |
| Samsung Galaxy A07 4G | 687 | 11,377 | [Jumia Egypt](https://www.jumia.com.eg/ar/galaxy-a07-dual-sim-4g-128gb4gb-black-samsung-mpg3906916.html) |
| Samsung Galaxy A17 4G | 688 | 14,999 | [Jumia Egypt](https://www.jumia.com.eg/galaxy-a17-dual-sim-4g-6gb-128gb-black-samsung-mpg3970941.html) |
| Samsung Galaxy A37 5G | 689 | 25,060 | [Jumia Egypt](https://www.jumia.com.eg/ar/galaxy-a37-dual-sim-5g-8gb-256gb-awesome-gray-green-samsung-mpg3968008.html) |
| realme C85 4G | 690 | 15,990 | [Jumia Egypt · Dream 2000](https://www.jumia.com.eg/realme-c85-dual-sim-256gb-8gb-ram-4g-lte-swan-black-134148126.html) |
| OPPO A6 4G | 691 | 18,390 | [Jumia Egypt · Dream 2000](https://www.jumia.com.eg/oppo-a6-dual-sim-256gb-8gb-ram-4g-lte-sapphire-blue-134343120.html) |
| Apple AirPods Pro 2 | 31 | 12,500 | [Technology Valley Egypt](https://tv-it.com/products/airpods-pro-2nd-generation-with-magsafe-usbc) |
| Anker Soundcore R50i | 692 | 1,055 | [CairoVolt](https://cairovolt.com/en/soundcore/audio/anker-soundcore-r50i) |
| Anker Soundcore Liberty 4 NC | 693 | 2,745 | [CairoVolt](https://cairovolt.com/en/soundcore/audio/soundcore-liberty-4-nc) |
| HP OmniBook 3 16-bu0305dx | 800 | 34,444 | [Compumarts](https://www.compumarts.com/products/hp-omnibook-3-16-bu0305dx-core-ultra-5-225u-8gb-ram-512gb-ssd-16-wuxga-touch-intel-graphics-windows-11-mica-silver) |

## Checks
- The storefront filter returned 10 items in each category; verified in Arabic and English. New model photos loaded on the storefront.
- Live assistant: Samsung Galaxy A07 4G (11,377), realme C85 4G (15,990), Xiaomi Redmi Note 15 4G (17,980); HP Laptop 15-fd0531nia (22,222), Lenovo IdeaPad Slim 3 15IRU8 (25,375), ASUS Vivobook 15 X1504MA-BQL855W (35,999); Anker Soundcore R50i (1,055), Anker Soundcore Liberty 4 NC (2,745), Apple AirPods Pro 2 (12,500). All results showed retailer links.
- A laptop budget of EGP 23,000 recommended the in-stock HP 15-fd0531nia at EGP 22,222 and skipped the sold-out Dell.
- Added the HP in the live storefront, checked the amount, then removed only that test item. A pre-existing unorderable product in the user's cart prevented safe checkout without removing it. Confirmed a demo order for one R50i at EGP 1,055 on the same current frontend and catalog in a local isolated checkout account; order confirmation and empty cart displayed. No money or shipping involved.
- Seeded SQLite, indexed all 54 products in Chroma, and switched the chat cache namespace. Backend tests: 162 passed; frontend tests and production build passed.
