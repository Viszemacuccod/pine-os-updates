# Pine OS updates

The apt repository Pine OS gets its updates from (Settings > Pine Update).
Newest Pine OS version: **0.9.0 alpha** (UI overhaul: Modern taskbar, Liquid Glass, older versions) -
source and tag: [`source-0.9.0-alpha`](../../tree/source-0.9.0-alpha), [`v0.9.0_alpha`](../../releases/tag/v0.9.0_alpha).
It is an early test version and is **not in the update channel yet**: Pine Update still offers
**0.8.9.5 stable**, the latest version published here.

Installed Pine OS systems already list it. By hand (`/etc/apt/sources.list.d/pine.sources`):

```
Types: deb
URIs: https://viszemacuccod.github.io/pine-os-updates
Suites: pine
Components: main
Signed-By: /usr/share/keyrings/pine-archive-keyring.gpg
```

The signing key: [pine-archive-keyring.gpg](pine-archive-keyring.gpg)
(fingerprint `74ADDB08DE68F1D8805C428E3B2890538E4C0E2F`).
