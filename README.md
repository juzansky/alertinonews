# AlertinoNEWS (v1.1.0)

**Autor:** Juzan  
**Verzia:** 1.1.0  
**Posledná aktualizácia:** December 2026  

**AlertinoNEWS** je automatizovaný makroekonomický analytický bot v jazyku Python pre intraday a swing obchodníkov. Sleduje ekonomický kalendár a správy na **ForexFactory**, spracováva ich pomocou umelej inteligencie (**Google Gemini AI**) a posiela štruktúrované analýzy v slovenčine priamo na **Discord** – vrátane dopadu na 8 hlavných mien aj futures/komoditné inštrumenty **ES, NQ, GC a CL**.

---

## Hlavné funkcie

1. **Ranný Daily Gameplan (od 07:00 SEČ)**
   * Raz denne odošle súhrnnú kartu dňa s celkovým sentimentom trhu (*Risk-On / Risk-Off*), maticou najsilnejších a najslabších mien (*Strong vs. Weak*), výhľadom pre **ES, NQ, GC a CL** a hlavnou udalosťou dňa.
2. **Intraday & Swing analýza udalostí (Forex + Futures)**
   * Filtruje dôležité **červené (`High`)** a **oranžové (`Medium`)** udalosti pre 8 hlavných mien (`USD`, `EUR`, `GBP`, `JPY`, `AUD`, `CAD`, `NZD`, `CHF`).
   * Pri každej udalosti vyhodnocuje aj očakávaný pohyb a korelácie pre **ES (S&P 500)**, **NQ (Nasdaq 100)**, **GC (Zlato)** a **CL (Ropa WTI)**.
   * Automaticky prepočítava časy udalostí na stredoeurópsky čas (**SEČ**).
3. **Dvojitý zdroj článkov (ForexFactory News + Google News RSS)**
   * Ku každej udalosti vyhľadá súvisiace aktuálne články (vrátane komoditných a indexových správ) priamo na ForexFactory alebo cez záložný RSS feed, vytiahne ich obsah a zahrnie ich do AI analýzy vrátane klikateľných odkazov.
4. **Kill-Switch výstrahy (15 – 25 minút pred správou)**
   * Pred zverejnením červených (`High`) dát odošle urgentné upozornenie na ochranu otvorených intraday pozícií na menách aj futures inštrumentoch (`ES`, `NQ`, `GC`, `CL`) pred roztiahnutím spreadov a zvýšenou volatilitou.
5. **Automatické vyhodnotenie výsledkov (`Actual`)**
   * Hneď po zverejnení skutočného čísla porovná `Actual` s prognózou (`Forecast`) a predošlou hodnotou (`Previous`) a zhodnotí býčí alebo medvedí dopad na meny a futures trhy.

---

## Inštalácia a požiadavky

Vyžaduje **Python 3.10+**. Potrebné knižnice nainštalujete jedným príkazom:

```bash
py -m pip install -r requirements.txt
```

---

## Nastavenie (`.env`)

V koreňovom priečinku projektu skopírujte súbor `.env.example` do `.env` a doplňte svoj Gemini API kľúč a Discord Webhook URL:

```env
GEMINI_API_KEY=vas_google_gemini_api_kluc
DISCORD_WEBHOOK_URL=https://discord.com/api/webhooks/vas_discord_webhook
```

---

## Spustenie

### 1. Testovacie spustenie v konzole (s výpisom logov)
```bash
py alertinonews.py
```

### 2. Tichý beh na pozadí (bez otvoreného okna)
```bash
pyw alertinonews.py
```
*Pre ukončenie bota na pozadí otvorte Správcu úloh (`Ctrl + Shift + Esc`) a ukončite proces `pyw.exe` / `pythonw.exe`.*

---

## Automatické spustenie po štarte Windows

1. V priečinku projektu vytvorte súbor `start_alertino.bat` s nasledujúcim obsahom:
   ```bat
   @echo off
   cd /d "%~dp0"
   start "" pyw alertinonews.py
   ```
2. Stlačte `Win + R`, napíšte `shell:startup` a stlačte **Enter**.
3. Do otvoreného priečinka vložte **odkaz (zástupcu)** na súbor `start_alertino.bat`.

---

## Štruktúra projektu

```text
AlertinoNEWS/
├── alertinonews.py           # Hlavný zdrojový kód bota (v1.1.0)
├── requirements.txt          # Zoznam potrebných Python knižníc
├── .env.example              # Šablóna pre API kľúče
├── .gitignore                # Ochrana pred nahratím citlivých súborov na GitHub
├── README.md                 # Dokumentácia projektu
├── ff_week_cache.json        # Lokálna cache kalendára (vytvorí sa automaticky)
└── sent_ff_events_v3.txt     # História odoslaných správ proti duplicite
```

---

## Verziovanie (Changelog)

* **v1.1.0 (December 2026)** – *Autor: Juzan*
  * Pridané sledovanie a AI vyhodnocovanie dopadu na futures inštrumenty **ES (S&P 500)**, **NQ (Nasdaq 100)**, **GC (Zlato)** a **CL (Ropa WTI)**.
  * Rozšírené vyhľadávanie súvisiacich článkov a Kill-Switch výstrah aj o indexové a komoditné správy.
* **v1.0.2 (December 2026)** – *Autor: Juzan*
  * Pridané sledovanie švajčiarskeho franku (`CHF`) do `TARGET_CURRENCIES`.
* **v1.0.1 (December 2026)** – *Autor: Juzan*
  * Pridaný dvojitý zdroj súvisiacich článkov (ForexFactory News + záložný Google News RSS feed).
* **v1.0.0 (December 2026)** – *Autor: Juzan*
  * Prvé produkčné vydanie **AlertinoNEWS** s napojením na ForexFactory Calendar, Gemini AI, ranným Daily Gameplan prehľadom a 15-minútovým Kill-Switch alertom.
