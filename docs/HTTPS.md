# HTTPS na LAN (PWA a service worker)

Proč to řešit: service worker a instalace PWA vyžadují **secure context**.
`http://127.0.0.1` a `http://localhost` secure context jsou, ale
`http://192.168.x.x:8770` ne. Přes plain LAN HTTP deska funguje, jen se
neregistruje service worker (žádný offline shell ani TTS cache) a aplikace
nejde nainstalovat jako PWA.

Aplikace sama žádnou síť za běhu nepotřebuje; HTTPS řeší jen přístup z telefonu
v LAN. Všechny varianty níž terminují TLS před `chess-coach` na `127.0.0.1:8770`.

## Token a bezpečnost

- Server na loopbacku token nevyžaduje, dokud ho nezadáte. Za reverzní proxy
  server vidí spojení z `127.0.0.1`, takže **vždy spusťte server s tokenem**:
  `COACH_TOKEN=<dlouhý-náhodný-token> chess-coach --host 127.0.0.1 --port 8770`
  (nebo `--token ...`). Token vygenerujte např. `openssl rand -base64 24`.
- UI se na token zeptá jednou a uloží ho do `localStorage` (`coach.prefs`);
  posílá ho v hlavičce `Authorization: Bearer`. Nepředávejte token v URL
  (`?token=`) a v proxy logách hlavičku `Authorization`/`X-Coach-Token` nelogujte.
- Do repa nepatří privátní klíče, certifikáty ani tokeny; soubory s klíči držte
  `chmod 600`. Bind na `0.0.0.0` bez tokenu je chyba.

## 1. Caddy s interní CA (doporučeno pro LAN)

Caddy si vytvoří vlastní lokální CA, vydá cert pro jméno v `Caddyfile` a sám
zajistí obnovu. Na telefonu je potřeba nainstalovat kořenový certifikát Caddy
(`caddy trust` na desktopu; kořen najdete v Caddy data dir, typicky
`.../caddy/pki/authorities/local/root.crt`), jinak prohlížeč certifikát odmítne
a service worker se neregistruje. Jméno (`chess.lan`) musí být na zařízení
rozlišitelné (DNS na routeru, nebo hosts/mDNS).

```caddyfile
chess.lan:8443 {
    tls internal
    reverse_proxy 127.0.0.1:8770
}
```

```bash
COACH_TOKEN="$TOKEN" chess-coach --host 127.0.0.1 --port 8770 &
caddy run --config /etc/caddy/Caddyfile
```

Otevři `https://chess.lan:8443` a ověř `https://chess.lan:8443/api/health`.

## 2. mkcert

`mkcert` vyrobí lokální CA a cert s IP/SAN položkami; TLS ale pořád musí
ukončovat proxy (Caddy/nginx) nebo jiný terminátor. CA (`rootCA.pem`) musí být
nainstalovaná i na telefonu.

```bash
mkcert -install
mkcert -cert-file chess-cert.pem -key-file chess-key.pem chess.lan 192.168.x.x
chmod 600 chess-key.pem
```

V Caddy pak místo `tls internal` dej `tls /cesta/chess-cert.pem /cesta/chess-key.pem`;
v nginx `ssl_certificate` / `ssl_certificate_key`. Cert s IP v SAN funguje i pro
`https://192.168.x.x:8443` bez DNS jména.

## 3. nginx + certbot (jen s veřejným DNS)

Let's Encrypt HTTP-01 vyžaduje veřejné DNS jméno a dosažitelný port 80/443;
pro LAN-only jméno potřebujete DNS-01 a plugin poskytovatele DNS. Terminaci
nechte na nginx (`proxy_pass http://127.0.0.1:8770`), vystavte jen 443 a server
držte na loopbacku. Počítejte s tím, že cert je veřejně důvěryhodný, ale server
je vystavený do internetu — bez silného `COACH_TOKEN` a firewallu to nedělejte.

## 4. Tunely (Tailscale / Cloudflare Tunnel)

- **Tailscale** — `tailscale serve` zveřejní `http://127.0.0.1:8770` přes HTTPS
  na MagicDNS jménu tailnetu (HTTPS je potřeba v tailnetu zapnout). Služba je
  dostupná jen zařízením v tailnetu, do internetu nic nemíří. Vhodné pro vlastní
  telefon a notebook.
- **Cloudflare Tunnel** — `cloudflared tunnel --url http://127.0.0.1:8770` dá
  veřejnou HTTPS URL bez port forwardingu, ale **TLS končí u Cloudflare** a URL
  je bez Access politiky veřejná. Vždy zapněte Cloudflare Access (nebo aspoň
  `COACH_TOKEN`), neposílejte přes tunel nic citlivého a pamatujte, že tunel
  vyžaduje internet i pro samotné načtení stránky. Offline PWA režim po prvním
  načtení funguje dál.

## Kontrola

- `curl -I https://<host>:<port>/` → TLS bez chyby a `200`.
- DevTools → Application → Service Workers: `sw.js` je aktivní a cache je
  `coach-1.5.0` (+ `coach-tts-v1`).
- `GET /api/health` → `{"ok": true, "version": "1.5.0", "auth_required": true}`.
- PWA install prompt se objeví jen na HTTPS (nebo `localhost`); na iOS použij
  Sdílet → Přidat na plochu.
