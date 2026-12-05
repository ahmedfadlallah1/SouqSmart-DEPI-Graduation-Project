# SouqSmart: optional catalog advertisement

The manual responsive display unit is off by default. It is eligible after the first four matched products, with more catalog items below it. It never appears in chat, assistant replies, or a comparison table. An unfilled/failed slot disappears; the label appears only for a filled slot. The English label is **Advertisements**, as specified by the [AdSense placement policy](https://support.google.com/adsense/answer/1346295).

## Ownership verification before ads

In AdSense, go to **Sites → New site**, enter the public SouqSmart hostname, and choose the meta-tag or ads.txt verification method when offered. Copy the actual publisher ID. In the frontend build environment (or locally in `frontend/.env.local`, not committed) set:

```dotenv
ADSENSE_VERIFICATION_PUBLISHER_ID=
VITE_ADSENSE_ENABLED=false
```

Set the first value to the real `pub-…` or `ca-pub-…` ID and rebuild/redeploy the frontend. The site build emits a `google-adsense-account` meta tag in `index.html` and an authorized seller record at `/ads.txt`; it does not serve ads. Confirm both files load publicly, then return to AdSense, verify the site, and **Request review**. If AdSense will not accept the current Azure hostname or asks for another verification method, use the accepted public domain/method before continuing. Confirm the site's privacy disclosures and configure required consent controls (including Google's certified CMP for applicable EEA, UK, and Switzerland traffic) before turning on ads. See [site verification and review](https://support.google.com/adsense/answer/12131223) and [Google CMP requirements](https://support.google.com/adsense/answer/13554020).

## Activation only once eligible

On the exact AdSense property, once the site status is **Ready**, keep **Auto ads off** and **Fill empty in-page ads off**. Create one manual responsive **Display ads** unit and copy the unit's publisher/client ID and numeric slot ID. Enable these at frontend **build time** and redeploy:

```dotenv
ADSENSE_VERIFICATION_PUBLISHER_ID=
VITE_ADSENSE_CLIENT_ID=
VITE_ADSENSE_SLOT_ID=
VITE_ADSENSE_ENABLED=true
```

Use the same real publisher ID for verification and serving. These IDs are public identifiers, not account credentials; never put a password/API key into a Vite variable. The Dockerized static frontend must be rebuilt for any setting change; setting variables in the FastAPI container does not change the existing frontend assets. A deployment with an empty/invalid ID or disabled flag makes no AdSense request. The application does not know approval status; leave the flag off while the site is under review. Do not click real ads to test.

## Safe testing

Use the frontend fixture with a mocked ad script and valid-shaped dummy identifiers. Check the unit stays after the fourth product, shows the localized label only when marked `filled`, and collapses on `unfilled` or script failure. Do not include the dummy config in a deploy. Use browser mobile emulation for Arabic/English and both themes; verify no Google ad requests occur at all when disabled.
