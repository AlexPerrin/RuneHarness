---
slug: h-live-central-cert-mismatch
track: harness
priority: P1
---
# live-desktop's sign_in trusts state/live/token/tls.pem, the live Central serves another certificate

Run 368 (2026-11-09 ~10:35 ET): tools/api-probe.sh -> tracks/fork/track.sh live-desktop client-api-probe-self-setup failed at sign_in: 'live-desktop ended before it was logged in, at: code=$(curl -fsS --cacert state/live/token/tls.pem ... https://127.0.0.1:8443/oauth2/auth ...) (status 60)', curl: self-signed certificate. state/live/token/tls.pem (made Nov 3, SHA1 D7:DE:85:F8:46:0B:23:62:60:B9:6C:08:93:CA:AD:E1:B6:24:D9:8A, notAfter 2036-10-31) is not the certificate osrs-openrune (up 40 min) serves on 127.0.0.1:8443 (SHA1 72:AB:30:45:1B:A5:39:DA:EB:90:7E:18:A0:12:1C:FB:FE:94:F0:1C, notAfter 2036-10-30): the deploy bakes a keystore other than the live tls.pem/tls.key, or a stale one. Done when deploy's https OIDC check with state/live/token/tls.pem passes on the running live stack (it must fail this deploy as it stands) and live-desktop reaches LIVE_DESKTOP. Log: state/client-api-probe-self-setup/probe-368.log.
