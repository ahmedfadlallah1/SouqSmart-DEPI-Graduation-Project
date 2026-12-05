# Merchant marks

Local identification assets from retailer-controlled sites. Merchant names remain
visible and accessible next to the mark. The marks do not imply an endorsement,
partnership or an affiliate link.

- [Aman](https://aman.eg/wp-content/themes/aman-holding-theme/assets/icons/logo.png)
- [Jumia official media kit](https://group.jumia.com/press/media-kit) ([asset](https://group.jumia.com/download/images/press/hd/logos/jumia-group-logo-high-resolution.png))
- [noon storefront icon](https://f.nooncdn.com/s/app/com/noon/icons/favicon_yellow.ico)
- [Amazon Egypt storefront icon](https://www.amazon.eg/favicon.ico)
- [B.TECH storefront icon](https://btech.com/favicon.ico)
- [2B storefront icon](https://2b.com.eg/favicon.ico)
- [Dream 2000 storefront icon](https://dream2000.com/cdn/shop/files/logo_H-PNG.png?v=1779912493&width=180)
- [Compumarts](https://www.compumarts.com/cdn/shop/files/Compumarts_Logo_Blue.png?v=1739233880&width=180)

- [Tradeline storefront icon](https://tradelinestores.com/cdn/shop/files/logo3.png?v=1784731110&width=160)
- [Raneen storefront icon](https://www.raneen.com/media/favicon/default/fav.png)

New assets and exact aliases belong in the shared merchant registry. An unknown
merchant or failed asset shows a neutral shop icon rather than another brand.

For a new merchant, confirm the official store domain and the source of its logo or store icon.
Save a compact local asset in this directory and add its filename, source, known names and exact
domains to `frontend/src/components/merchantRegistry.json`. Both catalog evidence and live
offers use the same registry. Live offers with an intermediary link match by merchant name;
never use the intermediary logo for the retailer or rewrite the offer link.

Run `node --test frontend/tests/merchantMark.test.mjs` from the project root before deploying
(requires Python 3 for the catalog coverage check). The test detects new unbranded catalog
stores. Safqa is the known exception until its exact store provides a verifiable mark.

For an unregistered store, cards request the server's automatic brand resolver.
Only the verified catalog origin or explicit store identity from PriceLens can
seed discovery. The resolver looks for the retailer's official logo or site icon,
and caches the normalized image. If the provider supplies only a name and has no
matching identity, the card keeps the retailer name visible without guessing a
logo or changing the original click URL.
