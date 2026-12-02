# AlertinoNEWS (v1.0.0)

**Autor:** Karol Misove  
**Verzia:** 1.0.0  
**Posledná aktualizácia:** December 2026  

**AlertinoNEWS** je automatizovaný makroekonomický analytický bot v jazyku Python pre intraday a swing obchodníkov. Sleduje ekonomický kalendár a správy na **ForexFactory**, spracováva ich pomocou umelej inteligencie (**Google Gemini AI**) a posiela štruktúrované analýzy v slovenčine priamo na **Discord**.

---

## Hlavné funkcie

1. **Ranný Daily Gameplan (od 07:00 SEČ)**
   * Raz denne odošle súhrnnú kartu dňa s celkovým sentimentom trhu (*Risk-On / Risk-Off*), maticou najsilnejších a najslabších mien (*Strong vs. Weak* pre swing obchodovanie) a hlavnou udalosťou dňa.
2. **Intraday & Swing analýza udalostí**
   * Filtruje iba dôležité **červené (`High`)** a **oranžové (`Medium`)** udalosti pre hlavné svetové meny (`USD`, `EUR`, `GBP`, `JPY`, `AUD`, `CAD`, `NZD`).
   * Automaticky prepočítava časy udalostí na stredoeurópsky čas (**SEČ**).
3. **Čítanie celého textu článkov z ForexFactory News**
   * Ku každej udalosti vyhľadá súvisiace aktuálne články na ForexFactory, stiahne ich obsah a zahrnie ich do AI analýzy vrátane priamych odkazov.
4. **Kill-Switch výstrahy (15 – 25 minút pred správou)**
   * Pred zverejnením červených (`High`) dát odošle urgentné upozornenie na ochranu otvorených intraday pozícií pred roztiahnutím spreadov a zvýšenou volatilitou.
5. **Automatické vyhodnotenie výsledkov (`Actual`)**
   * Hneď po zverejnení skutočného čísla porovná `Actual` s prognózou (`Forecast`) a predošlou hodnotou (`Previous`) a zhodnotí býčí alebo medvedí dopad na menu.

---

## Inštalácia a požiadavky

Vyžaduje **Python 3.10+**. Potrebné knižnice nainštalujete príkazom:

```bash
py -m pip install requests curl_cffi beautifulsoup4 google-genai python-dotenv
```

---

## Nastavenie (`.env`)

V koreňovom priečinku projektu vytvorte súbor `.env` a vložte doň svoj Gemini API kľúč a Discord Webhook URL:

```env
GEMINI_API_KEY=vas_google_gemini_api_kluc
DISCORD_WEBHOOK_URL=https://discord.com
```

---

## Spustenie

### 1. Testovacie spustenie v konzole (s výpisom logov)
```bash
py alertino_news.py
```

### 2. Tichý beh na pozadí (bez otvoreného okna)
```bash
pyw alertino_news.py
```
*Pre ukončenie bota na pozadí otvorte Správcu úloh (`Ctrl + Shift + Esc`) a ukončite proces `pyw.exe` / `pythonw.exe`.*

---

## Automatické spustenie po štarte Windows

1. V priečinku projektu vytvorte súbor `start_alertino.bat` s nasledujúcim obsahom:
   ```bat
   @echo off
   cd /d "%~dp0"
   start "" pyw alertino_news.py
   ```
2. Stlačte `Win + R`, napíšte `shell:startup` a stlačte **Enter**.
3. Do otvoreného priečinka vložte **odkaz (zástupcu)** na súbor `start_alertino.bat`.

---

## Štruktúra projektu

```text
AlertinoNEWS/
├── alertino_news.py          # Hlavný zdrojový kód bota (v1.0.0)
├── .env                      # Konfigurácia API kľúčov (nezdieľať verejne)
├── README.md                 # Dokumentácia projektu
├── ff_week_cache.json        # Lokálna cache kalendára (vytvorí sa automaticky)
└── sent_ff_events_v3.txt     # História odoslaných správ proti duplicite
```

---

## Verziovanie (Changelog)

* **v1.0.0 (December 2026)** – *Autor: Juzan - Karol Misove*
  * Prvé produkčné vydanie **AlertinoNEWS**.
  * Integrácia ForexFactory Calendar JSON feedu + scraping plných textov z ForexFactory News (`curl_cffi` + `BeautifulSoup`).
  * Napojenie na model `gemini-3.5-flash-lite` so slovenským analytickým promptom pre intraday a swing trading.
  * Pridaný ranný Daily Gameplan, 15-minútový Kill-Switch alert a nepretržitý beh na pozadí.
