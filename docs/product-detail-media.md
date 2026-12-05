# Product detail gallery image audit

The detail page uses a separate gallery manifest, matched to the exact model
name, brand and category. The MacBook Air M2 set is specifically for the
13.6-inch A2681 chassis, not the 15-inch model. The photographs do not prove
the seller's memory/storage configuration. Differences in physical finish
are stated next to the photos. The separate verified variant and offer are
presented in the purchase information.

Of the 54 models in the versioned catalog, 2 now have multiple sourced
photographs, 4 have one sourced photograph, 33 have one labeled illustration,
and 15 have no gallery asset. Four models have new split preview/zoom assets
(seven photos total). The other two single sourced photographs retain the
existing 440 × 330 thumbnail without a zoom asset. Illustrations also have no
zoom asset. No official product videos were verified for this release; no
video controls appear.

The 14 already-linked retailer images in the catalog have no independent
redistribution authorization documented, so the detail gallery does not
download, copy, or hotlink them. Existing catalog cards are unchanged.
The remaining asset omission is deliberate: the existing [AirPods Pro 2
reference](https://commons.wikimedia.org/wiki/File:AirPods_Pro_(2nd_generation).jpg)
is dated May 2023 and predates Apple's [September 2023 USB-C
revision](https://www.apple.com/newsroom/2023/09/apple-upgrades-airpods-pro-2nd-generation-with-usb-c-charging/);
the current catalog offer specifies USB-C.

## New photos mirrored under their original licenses

| Product and view | Original size, viewed upright | Original and creator | License |
|---|---:|---|---|
| MacBook Air M2 A2681, keyboard/display | 4080 × 3060 | [Interface](https://commons.wikimedia.org/wiki/File:MacBook_Air_(A2681)_Interface.jpg), メイド理世 | CC BY-SA 4.0 |
| MacBook Air M2 A2681, lid | 4080 × 2292 | [Front cover](https://commons.wikimedia.org/wiki/File:MacBook_Air_(A2681)_front.jpg), メイド理世 | CC BY-SA 4.0 |
| MacBook Air M2 A2681, underside | 4080 × 2292 | [Rear/underside](https://commons.wikimedia.org/wiki/File:MacBook_Air_(A2681)_rear.jpg), メイド理世 | CC BY-SA 4.0 |
| Galaxy A56 5G, cameras and rear | 2268 × 4032 | [Rear](https://commons.wikimedia.org/wiki/File:SmsnGlxA565gBack2026040500.jpg), OnionBulb | CC BY-SA 4.0 |
| Galaxy A56 5G, front display | 2268 × 4032 | [Front](https://commons.wikimedia.org/wiki/File:SmsnGlxA565gFront2026040500.jpg), OnionBulb | CC BY-SA 4.0 |
| iPhone 15 Black, rear | 3024 × 4032 | [Rear](https://commons.wikimedia.org/wiki/File:Back_of_iPhone_15.jpg), ThePhotoGraphIc | CC BY-SA 4.0 |
| AirPods 4, case and earbuds | 2685 × 2752 | [Open case](https://commons.wikimedia.org/wiki/File:Airpods_4.jpg), AppleFans 1 | CC0 1.0 |

The Galaxy pair shows a lighter finish than the catalog's Graphite offer.
The MacBook finish is not reliably established in the photos. The iPhone
photo matches the black finish but does not establish its storage. The
AirPods image does not establish whether ANC is available. These notes
are part of the gallery metadata in both languages.

The preview and zoom derivatives use [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)
or [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) as listed.
No composition, product geometry, or color was changed: derivatives were
EXIF-orientated, resized without upscaling, re-encoded to WebP, and stripped
of camera metadata with ImageMagick. No images were cropped or generated
for these seven derivatives. Preview long edge: 760 px, quality 83;
zoom long edge: 2400 px, quality 86. Per-file credits and license links
are included on the gallery. Previews range from about 6–38 KB and zoom
variants from about 55–344 KB. The catalog loads lightweight previews for the upgraded models, not these zoom assets;
the detail gallery loads the large asset only on inspection.

To reproduce a derivative, download the original linked above and run
`magick original.jpg -auto-orient -strip -resize "760x760>" -quality 83 -define webp:method=6 product-preview.webp`,
or use `2400x2400>` and quality 86 for zoom.
