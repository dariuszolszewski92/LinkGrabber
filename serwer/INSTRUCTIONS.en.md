# LinkGrabber Relay – phone links away from home

*[Polski](INSTRUKCJA.md) · English*

From your phone you can send **any link** to LinkGrabber: a video, music, an article, a recipe or a shop product.
On the phone page you choose:

* **Save**: the link goes to the **Links** tab in the program;
* **Save and download**: if the link leads to a video or music, the program also downloads it right away.

**Sharing straight from apps (Android):** open the page from the QR code through your server and tap
**Install on phone** (or choose **Add to Home screen** in the Chrome menu). LinkGrabber then appears in the
**Share** menu of TikTok, YouTube, Facebook or the browser, with no copying and pasting. This needs an HTTPS
connection, so it works only through the server, not over the home Wi-Fi alone. The feature is not available
on iPhone, but the page works there normally. The [Android app](../android/README.en.md) does the same without a server.

Without a relay, the phone sends links only while it is on the home Wi-Fi.
With your own Linux server, the phone page works anywhere, including mobile data.

```
phone ──HTTPS──▶  your server  ◀──HTTPS── LinkGrabber on the computer
       (sends a link)          (asks for new links by itself)
```

* The computer does **not** need to be reachable from the internet.
* While the computer is off, links wait on the server (up to 30 days) and reach the program when it starts.
* There are no accounts and no shared server: everyone uses their own.

## Installing from LinkGrabber (recommended)

1. In LinkGrabber click **From phone**, and in the **Away from home** section click **Set up**.
2. Enter the server address, SSH port, user and password – the same you use to log in over SSH.
3. Click **Install and connect**. The program uploads the files, installs the relay and connects to it.
   The password is used only for the installation and is not saved.

The **Domain** field is optional:

* **VPS with a public IP address**: leave it empty. The program uses a free address derived from the server's
  IP (the sslip.io service) and installs the HTTPS certificate itself.
* **VPS with a shared IP address** (e.g. Mikrus): leave it empty; the program finds the address
  the provider exposes.
* **Home server (homelab)**: enter the domain under which the server is reachable from the internet, see below.

## Home server (homelab)

The phone away from home must be able to reach the server, so you need:

1. **A domain pointing to your home IP address.** If your ISP changes the address, use dynamic DNS
   (e.g. DuckDNS or your router's DDNS feature).
2. **Access to the server from the internet**, one of:
   * **forwarding ports 80 and 443** on the router to the server. The relay installs Caddy with an HTTPS certificate itself;
   * **an existing reverse proxy** (Nginx Proxy Manager, Traefik, nginx…) on ports 80/443. The installer detects it
     and leaves it alone. The relay listens on port **8787**, and you add an entry in your proxy:
     domain → `http://SERVER-ADDRESS:8787`.

If your ISP gives you no public IPv4 address (CGNAT), port forwarding won't work. Then you need
a tunnel (e.g. Cloudflare Tunnel) or a VPS.

In the **Server** field enter the server's address on the home network (e.g. `192.168.1.50`), and in **Domain**
its internet address.

## Security

* The server has two random keys:
  * the **send key** is part of the phone page address and only allows adding a link;
  * the **receive key** is known only to LinkGrabber, and only it can read the links.
* Database sync (links, history, downloaded list, followed channels) keeps a copy on the server
  (`/var/lib/lg-relay/lg_relay.db`). Access needs the receive key, or the send key – so that the phone app
  sees the same data. Treat the phone page QR code like a password.
* An older installation (without `lgdb.py`) works as before, only without sync – reinstall the server
  from LinkGrabber to enable it.
* The relay runs as a separate unprivileged user and can write only to `/var/lib/lg-relay`.
* Addresses containing keys are not logged, and repeated attempts to guess a key are answered more and more slowly.

## Manual installation (advanced)

On a Debian or Ubuntu server, as root, in the folder with these files:

```
sh instaluj.sh lg.example.com                  # domain; HTTPS via Caddy (or port 8787 when 80/443 are taken)
sh instaluj.sh --port PORT address.example.com # the provider supplies HTTPS to the given port
```

At the end the installer prints a **connection code** (`https://…/r/…`). Paste it into the **Server** field
in LinkGrabber; the other fields hide and you just click **Connect**.

| What | Command on the server |
|---|---|
| Show the connection code again | `runuser -u lg-relay -- python3 /opt/lg-relay/lg_relay.py kod https://YOUR-ADDRESS --data /var/lib/lg-relay/lg_relay.json` |
| New keys (e.g. when someone learned the page address) | the same with `nowe-klucze` instead of `kod`, then `systemctl restart lg-relay` |
| Service status | `systemctl status lg-relay` |
| Uninstall | `systemctl disable --now lg-relay`; if Caddy was used, remove the `# lg-relay` block from `/etc/caddy/Caddyfile` and `systemctl reload caddy` |
