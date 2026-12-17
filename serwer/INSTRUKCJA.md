# LinkGrabber Relay – linki z telefonu także poza domem

Z telefonu możesz wysłać do LinkGrabbera **dowolny link**: film, muzykę, artykuł, przepis albo produkt ze sklepu.
Na stronie w telefonie wybierasz:

* **Zapisz**: link trafia do zakładki **Linki** w programie;
* **Zapisz i pobierz**: dodatkowo, jeśli link prowadzi do filmu albo muzyki, program od razu go pobiera.

**Udostępnianie prosto z aplikacji (Android):** otwórz stronę z kodu QR przez Twój serwer i kliknij
**Zainstaluj na telefonie** (albo w menu Chrome wybierz **Dodaj do ekranu głównego**). LinkGrabber pojawi się
wtedy w menu **Udostępnij** w TikToku, YouTube, Facebooku czy przeglądarce, bez kopiowania i wklejania. Wymaga to
połączenia HTTPS, więc działa tylko przez serwer, a nie przez samo domowe Wi-Fi. Na iPhonie ta funkcja jest
niedostępna, ale strona działa tam normalnie.

Bez dodatkowego serwera telefon wysyła linki tylko wtedy, gdy jest w domowym Wi-Fi.
Gdy podłączysz własny serwer z Linuksem, strona na telefonie działa wszędzie, także na danych mobilnych.

```
telefon ──HTTPS──▶  Twój serwer  ◀──HTTPS── LinkGrabber na komputerze
          (wysyła link)          (sam pyta o nowe linki)
```

* Komputer **nie musi** być widoczny z internetu.
* Gdy komputer jest wyłączony, linki czekają na serwerze (do 30 dni) i trafią do programu po jego włączeniu.
* Nie ma kont ani wspólnego serwera: każdy używa własnego.

## Instalacja z LinkGrabbera (zalecana)

1. W LinkGrabberze kliknij **Z telefonu**, a w sekcji **Poza domem** kliknij **Skonfiguruj**.
2. Wpisz adres serwera, port SSH, użytkownika i hasło, czyli to samo, czego używasz do logowania przez SSH.
3. Kliknij **Zainstaluj i połącz**. Program sam wgra pliki, zainstaluje pośrednika i się z nim połączy.
   Hasło służy tylko do instalacji i nie jest zapisywane.

Pole **Domena** jest opcjonalne:

* **VPS z publicznym adresem IP**: można zostawić puste. Program użyje darmowego adresu
  utworzonego z adresu IP serwera (usługa sslip.io), a certyfikat HTTPS zainstaluje sam.
* **VPS ze współdzielonym adresem IP** (np. Mikrus): zostaw puste, program sam ustali adres
  udostępniany przez dostawcę.
* **Serwer domowy (homelab)**: wpisz domenę, pod którą serwer jest widoczny z internetu, patrz niżej.

## Serwer domowy (homelab)

Telefon poza domem musi mieć jak dotrzeć do serwera, więc potrzebne są:

1. **Domena wskazująca na Twój domowy adres IP.** Jeśli operator zmienia Ci adres, użyj dynamicznego DNS
   (np. DuckDNS albo funkcji DDNS w routerze).
2. **Dostęp z internetu do serwera**, jedna z dwóch możliwości:
   * **przekierowanie portów 80 i 443** w routerze na serwer. Pośrednik sam zainstaluje Caddy z certyfikatem HTTPS;
   * **masz już reverse proxy** (Nginx Proxy Manager, Traefik, nginx…) na portach 80/443. Instalator to wykryje
     i nie będzie go ruszał. Pośrednik będzie słuchał na porcie **8787**, a Ty dodajesz w swoim proxy wpis:
     domena → `http://ADRES-SERWERA:8787`.

Jeśli operator nie daje publicznego adresu IPv4 (CGNAT), przekierowanie portów nie zadziała. Wtedy potrzebny
jest tunel (np. Cloudflare Tunnel) albo VPS.

W polu **Serwer** wpisz adres serwera w sieci domowej (np. `192.168.1.50`), a w polu **Domena** jego adres z internetu.

## Bezpieczeństwo

* Serwer ma dwa losowe klucze:
  * **klucz wysyłania** jest w adresie strony na telefonie i pozwala tylko dodać link;
  * **klucz odbioru** zna tylko LinkGrabber i tylko z nim można odczytać linki.
* Synchronizacja baz (linki, historia, lista pobranych, obserwowane) przechowuje ich kopię na serwerze
  (`/var/lib/lg-relay/lg_relay.db`). Dostęp do niej daje klucz odbioru, a także klucz wysyłania – tak, żeby
  aplikacja na telefonie widziała tę samą bazę. Kod QR strony na telefon traktuj więc jak hasło.
* Starsza instalacja (bez pliku `lgdb.py`) działa jak dawniej, tylko bez synchronizacji – zainstaluj serwer ponownie
  z LinkGrabbera, żeby ją włączyć.
* Pośrednik działa jako osobny użytkownik bez uprawnień i może zapisywać tylko w `/var/lib/lg-relay`.
* Adresy z kluczami nie trafiają do logów, a kolejne próby zgadnięcia klucza są coraz wolniej obsługiwane.

## Instalacja ręczna (dla zaawansowanych)

Na serwerze z Debianem lub Ubuntu, jako root, w folderze z tymi plikami:

```
sh instaluj.sh lg.example.com                  # domena; HTTPS przez Caddy (albo port 8787, gdy 80/443 są zajęte)
sh instaluj.sh --port PORT adres.example.com   # dostawca sam zapewnia HTTPS do wskazanego portu
```

Na końcu instalator wypisze **kod połączenia** (`https://…/r/…`). Wklej go w LinkGrabberze w polu **Serwer**,
a pozostałe pola się schowają i wystarczy kliknąć **Połącz**.

| Co | Polecenie na serwerze |
|---|---|
| Pokaż kod połączenia ponownie | `runuser -u lg-relay -- python3 /opt/lg-relay/lg_relay.py kod https://TWOJ-ADRES --data /var/lib/lg-relay/lg_relay.json` |
| Nowe klucze (np. gdy ktoś poznał adres strony) | to samo, ale `nowe-klucze` zamiast `kod`, potem `systemctl restart lg-relay` |
| Stan usługi | `systemctl status lg-relay` |
| Odinstalowanie | `systemctl disable --now lg-relay`; jeśli był użyty Caddy, usuń blok `# lg-relay` z `/etc/caddy/Caddyfile` i `systemctl reload caddy` |
