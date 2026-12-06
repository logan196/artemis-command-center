# Artemis Command Center

Private. The app ships only as an encrypted bundle (`app.enc.json`, AES-256-GCM). `index.html` is the lock screen: unlock with the password, or with Touch ID / Face ID after enabling it once per device (WebAuthn passkey with the PRF extension; the wrap lives in that browser's localStorage, never in this repo).

`cells.bin` and `cells_meta.json` are a public GBM dataset's 3-D UMAP and are served unencrypted.
