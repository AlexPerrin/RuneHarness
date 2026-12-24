---
slug: central-242-login-rsa-block-fits
track: central
priority: P1
deps:
- central-sign-in-first-account
---
# A 242 client's token login overflows the 1024-bit RSA block: Central's session id and login token are too long

Run 463 (probe for h-desktop-runelite-242): a 242 RuneLite (1.13.6) desktop reaches the game login and RSProx rejects it with 'Invalid RSA' (state/h-desktop-runelite-242/desktop1.log). Cause: revision 242 adds the launcher's JX_SESSION_ID to the RSA block of the login (rsprot osrs-242 GameLoginDecoder: after the token, g1 flag + gjstr jxSessionId; injected-client 1.13.6 aes() writes it there, encrypting with ar.ao). The plaintext is now 1 + 16 seed + 8 session + 5 otp + 1 auth type + token(66 + 1) + 1 + session id(32 + 1) = 132 bytes, larger than the 1024-bit server key (128 bytes, state/<slug>/key/game.key) and RSProx's 1008-bit key (126 bytes, Rsa.CLIENT_KEY_LENGTH; its RuneLite patcher refuses a modulus longer than the client's 1024-bit one), so RSA wraps and the decrypted block does not start with 1. The 241 block (99 bytes, no session id) fits, which is why 241 ups log in. Central mints both strings: SignInService.randomId() (16 random bytes as 32 hex chars, the session id) and mintLoginToken ('<account>.<exp>.<base64url HMAC-SHA256>', 66 chars for an 11-char account). Done when a 242 token login's RSA plaintext fits 126 bytes with margin (token + session id together at most 92 chars; e.g. the session id as 16 random bytes base64url, 22 chars as Jagex's, giving 122 bytes), the session id and token still unguessable, and an up of a 242 tree (tracks/fork/track.sh up of the h-desktop-runelite-242 branch with or:fb58e1624aa3) logs its desktop in. The same overflow hits any 242 client logging in by token direct to the server (1024-bit key), the Android 242 client included.
