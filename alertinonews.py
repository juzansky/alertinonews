# -*- coding: utf-8 -*-
"""
Projekt: AlertinoNEWS
Verzia: 1.1.0
Autor: Juzan
Dátum: December 2026
Popis: Automatizovaný makroekonomický bot sledujúci ForexFactory kalendár a správy,
       spracovávajúci dáta cez Google Gemini AI do slovenčiny pre Discord
       vrátane dopadu na forex meny (vrátane CHF) a futures inštrumenty (ES, NQ, GC, CL).
"""

import os
import json
import time
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime
import requests
from curl_cffi import requests as cffi_requests
from bs4 import BeautifulSoup
from google import genai
from google.genai import types
from dotenv import load_dotenv

__version__ = "1.1.0"
__author__ = "Juzan"
__project__ = "AlertinoNEWS"

load_dotenv()

FF_JSON_URL = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"
FF_NEWS_URL = "https://www.forexfactory.com/news"
FF_RSS_URL = "https://www.forexfactory.com/rss.php"
CACHE_FILE = "ff_week_cache.json"
CACHE_MAX_AGE_SECONDS = 600
HISTORY_FILE = "sent_ff_events_v3.txt"
CHECK_INTERVAL_SECONDS = 300

TARGET_CURRENCIES = {"USD", "EUR", "GBP", "JPY", "AUD", "CAD", "NZD", "CHF"}
TRACKED_INSTRUMENTS = ["ES (S&P 500)", "NQ (Nasdaq 100)", "GC (Zlato)", "CL (Ropa WTI)"]

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
DISCORD_WEBHOOK_URL = os.getenv("DISCORD_WEBHOOK_URL")

client = genai.Client(api_key=GEMINI_API_KEY)


def load_history():
    if os.path.exists(HISTORY_FILE):
        with open(HISTORY_FILE, "r", encoding="utf-8") as f:
            return set(f.read().splitlines())
    return set()


def save_to_history(record_key):
    with open(HISTORY_FILE, "a", encoding="utf-8") as f:
        f.write(record_key + "\n")


def fetch_calendar_data():
    if os.path.exists(CACHE_FILE):
        age = time.time() - os.path.getmtime(CACHE_FILE)
        if age < CACHE_MAX_AGE_SECONDS:
            with open(CACHE_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if data:
                    return data

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Accept": "application/json,text/plain,*/*",
    }
    response = requests.get(FF_JSON_URL, headers=headers, timeout=15)
    response.raise_for_status()

    text = response.text.strip()
    if not text or text.startswith("<"):
        if os.path.exists(CACHE_FILE):
            with open(CACHE_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        raise ValueError("ForexFactory dočasne obmedzil prístup ku kalendáru.")

    data = json.loads(text)
    with open(CACHE_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    return data


def fetch_latest_ff_news():
    news_items = []
    seen = set()

    try:
        response = cffi_requests.get(FF_NEWS_URL, impersonate="chrome", timeout=15)
        if response.status_code == 200:
            soup = BeautifulSoup(response.text, "html.parser")
            for a in soup.find_all("a", href=True):
                href = a["href"]
                if "/news/" in href and not href.endswith("/news/"):
                    full_url = href if href.startswith("http") else "https://www.forexfactory.com" + href
                    title = a.get_text(strip=True)
                    if full_url not in seen and len(title) > 20:
                        seen.add(full_url)
                        news_items.append({"title": title, "url": full_url})
    except Exception:
        pass

    try:
        rss_resp = cffi_requests.get(FF_RSS_URL, impersonate="chrome", timeout=12)
        if rss_resp.status_code == 200 and "<item>" in rss_resp.text:
            root = ET.fromstring(rss_resp.text)
            for item in root.findall(".//item"):
                title_el = item.find("title")
                link_el = item.find("link")
                if title_el is not None and link_el is not None:
                    title = (title_el.text or "").strip()
                    url = (link_el.text or "").strip()
                    if url and url not in seen and len(title) > 15:
                        seen.add(url)
                        news_items.append({"title": title, "url": url})
    except Exception:
        pass

    return news_items[:25]


def fetch_google_news_fallback(currency, event_title):
    extra_context = ""
    title_lower = event_title.lower()
    if "oil" in title_lower or "crude" in title_lower or currency in {"CAD", "USD"}:
        extra_context = " gold oil S&P 500 Nasdaq"

    query = urllib.parse.quote(f"{currency} {event_title} forex{extra_context}")
    rss_url = f"https://news.google.com/rss/search?q={query}&hl=en-US&gl=US&ceid=US:en"

    results = []
    try:
        resp = requests.get(rss_url, timeout=10)
        if resp.status_code == 200:
            root = ET.fromstring(resp.text)
            for item in root.findall(".//item")[:3]:
                title_el = item.find("title")
                link_el = item.find("link")
                if title_el is not None and link_el is not None:
                    results.append({
                        "title": (title_el.text or "").strip(),
                        "url": (link_el.text or "").strip(),
                        "body": "",
                    })
    except Exception:
        pass
    return results


def fetch_article_body(url):
    try:
        response = cffi_requests.get(url, impersonate="chrome", timeout=12)
        if response.status_code == 200:
            soup = BeautifulSoup(response.text, "html.parser")
            for tag in soup(["script", "style", "nav", "header", "footer"]):
                tag.decompose()
            paragraphs = [p.get_text(strip=True) for p in soup.find_all("p") if len(p.get_text(strip=True)) > 40]
            text = "\n".join(paragraphs)
            return text[:3500]
    except Exception:
        pass
    return ""


def find_related_news(currency, event_title, all_news):
    keywords = {currency.lower()}
    for word in event_title.lower().replace("-", " ").split():
        if len(word) > 3 and word not in {"rate", "index", "data", "news", "speech"}:
            keywords.add(word)

    currency_aliases = {
        "USD": ["fed", "powell", "fomc", "dollar", "us ", "u.s.", "s&p", "nasdaq", "gold", "treasury"],
        "EUR": ["ecb", "lagarde", "euro", "eurozone", "german"],
        "GBP": ["boe", "bailey", "pound", "sterling", "uk "],
        "JPY": ["boj", "ueda", "yen", "japan"],
        "AUD": ["rba", "bullock", "aussie", "australia", "gold"],
        "CAD": ["boc", "macklem", "loonie", "canada", "oil", "crude", "wti"],
        "NZD": ["rbnz", "kiwi", "zealand"],
        "CHF": ["snb", "schlegel", "swiss", "franc", "switzerland", "gold"],
    }
    keywords.update(currency_aliases.get(currency, []))
    keywords.update(["oil", "crude", "gold", "nasdaq", "s&p 500", "equities"])

    matched = []
    for item in all_news:
        title_lower = item["title"].lower()
        if any(kw in title_lower for kw in keywords):
            matched.append(dict(item))

    top_matches = matched[:2]
    for m in top_matches:
        m["body"] = fetch_article_body(m["url"])

    if not top_matches:
        top_matches = fetch_google_news_fallback(currency, event_title)

    return top_matches


def get_todays_important_events():
    events = fetch_calendar_data()
    now_local = datetime.now().astimezone()
    today_local = now_local.strftime("%Y-%m-%d")
    filtered = []

    for ev in events:
        impact = ev.get("impact", "")
        country = ev.get("country", "")
        if impact not in ["High", "Medium"] or country not in TARGET_CURRENCIES:
            continue

        raw_date = ev.get("date", "")
        try:
            dt_local = datetime.fromisoformat(raw_date).astimezone()
            if dt_local.strftime("%Y-%m-%d") == today_local:
                ev["local_time"] = dt_local.strftime("%H:%M")
                ev["minutes_until"] = (dt_local - now_local).total_seconds() / 60.0
                filtered.append(ev)
        except Exception:
            if raw_date.startswith(today_local):
                ev["local_time"] = raw_date[11:16]
                ev["minutes_until"] = 999
                filtered.append(ev)

    return filtered


def generate_daily_gameplan(events, all_news):
    events_summary = "\n".join(
        [
            f"- {e['local_time']} SEČ | [{e['country']}] {e['title']} (Priorita: {e['impact']}, Forecast: {e.get('forecast') or '-'}, Previous: {e.get('previous') or '-'})"
            for e in events
        ]
    )
    news_titles = "\n".join([f"- {n['title']}" for n in all_news[:12]])

    system_prompt = (
        "Si hlavný makro stratég pre komunitu intraday a swing obchodníkov, ktorí obchodujú forex "
        "a futures inštrumenty ES (S&P 500), NQ (Nasdaq 100), GC (Zlato) a CL (Ropa WTI). "
        "Vytvor ranný 'Daily Gameplan' v slovenčine na základe dnešného kalendára a správ. "
        "Štruktúra (max 1500 znakov, odrážky, tučné písmo):\n"
        "1. **Celkový sentiment trhu:** (Risk-On vs. Risk-Off nálada na základe správ)\n"
        "2. **Menová matica (Strong vs. Weak):** (Ktoré meny vrátane CHF majú fundamentálnu podporu a ktoré sú pod tlakom)\n"
        "3. **Výhľad pre ES, NQ, GC a CL:** (Očakávané smerovanie a korelácie pre indexy, zlato a ropu WTI)\n"
        "4. **Hlavný katalyzátor dňa:** (Najdôležitejší čas v SEČ a na čo si dať pozor pri riadení rizika)"
    )

    user_content = f"Dnešné udalosti:\n{events_summary}\n\nAktuálne správy z ForexFactory:\n{news_titles}"
    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=user_content,
        config=types.GenerateContentConfig(system_instruction=system_prompt, temperature=0.3),
    )
    return response.text


def analyze_event_with_gemini(event, related_news, is_result_update=False):
    title = event.get("title", "")
    country = event.get("country", "")
    impact = event.get("impact", "")
    forecast = event.get("forecast") or "Neuvedené"
    previous = event.get("previous") or "Neuvedené"
    actual = event.get("actual") or "Zatiaľ nezverejnené"
    local_time = event.get("local_time", "")

    priority_sk = "VYSOKÁ (Červená)" if impact == "High" else "STREDNÁ (Oranžová)"

    news_blocks = []
    for n in related_news:
        block = f"Titulok: {n['title']}"
        if n.get("body"):
            block += f"\nVýňatok z článku: {n['body'][:1200]}"
        news_blocks.append(block)
    news_text = "\n\n".join(news_blocks) if news_blocks else "Žiadne priame články v FF News."

    if is_result_update:
        mode_instruction = (
            "REŽIM: VÝSLEDOK PRÁVE ZVEREJNENÝ (ACTUAL). Porovnaj Actual s Forecast a Previous.\n"
            "Štruktúra:\n"
            "1. **Vyhodnotenie čísel:** (Je výsledok býčí/medvedí pre menu a o koľko prekonal/zaostal za očakávaniami?)\n"
            "2. **Intraday reakcia (Forex & Futures):** (Aký pohyb a volatilitu čakať na menových pároch aj inštrumentoch ES, NQ, GC, CL?)\n"
            "3. **Swing dopad:** (Mení tento výsledok širší výhľad pre centrálnu banku, výnosy a viacdňový trend?)"
        )
    else:
        mode_instruction = (
            "REŽIM: PRÍPRAVA PRED UDALOSŤOU. Zameraj sa na očakávania trhu a scenáre.\n"
            "Štruktúra:\n"
            "1. **Podstata a očakávania:** (Čo ukazovateľ sleduje, čo naznačuje prognóza a kontext zo súvisiacich článkov)\n"
            "2. **Intraday plán (Forex + ES, NQ, GC, CL):** (Ktoré menové páry a ktoré z inštrumentov ES/NQ/GC/CL budú najcitlivejšie, riziko spreadov)\n"
            "3. **Swing kontext:** (Prečo je udalosť dôležitá pre strednodobý trend, sadzby a komoditné/indexové trhy)"
        )

    system_prompt = (
        "Si skúsený inštitucionálny makro analytik pre komunitu intraday a swing obchodníkov. "
        "Sleduješ hlavné forex meny (vrátane CHF) aj futures trhy ES (S&P 500), NQ (Nasdaq 100), GC (Zlato) a CL (Ropa WTI). "
        "Píš v slovenčine, vecne, stručne a prakticky (použi tučné písmo a odrážky). "
        f"{mode_instruction}\n"
        "Celý výstup musí mať maximálne 1450 znakov."
    )

    user_content = (
        f"Udalosť: {title} ({country})\n"
        f"Priorita: {priority_sk} | Čas (SEČ): {local_time}\n"
        f"Actual: {actual} | Forecast: {forecast} | Previous: {previous}\n\n"
        f"Súvisiace články:\n{news_text}"
    )

    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=user_content,
        config=types.GenerateContentConfig(system_instruction=system_prompt, temperature=0.3),
    )
    return response.text


def send_discord_embed(title, description, color, url="https://www.forexfactory.com/calendar"):
    payload = {
        "username": f"{__project__} v{__version__}",
        "embeds": [
            {
                "title": title[:256],
                "url": url,
                "description": description[:4000],
                "color": color,
                "footer": {
                    "text": f"{__project__} v{__version__} by {__author__} | Forex, ES, NQ, GC, CL"
                },
            }
        ],
    }
    response = requests.post(DISCORD_WEBHOOK_URL, json=payload)
    response.raise_for_status()


def run_check_cycle():
    sent_records = load_history()
    now_local = datetime.now().astimezone()
    today_str = now_local.strftime("%Y-%m-%d")

    events = get_todays_important_events()
    if not events:
        return

    all_news = fetch_latest_ff_news()
    print(f"[{now_local.strftime('%H:%M:%S')}] Priame články z FF: {len(all_news)}")

    gameplan_key = f"GAMEPLAN_{today_str}"
    if now_local.hour >= 7 and gameplan_key not in sent_records:
        print(f"[{now_local.strftime('%H:%M:%S')}] Generujem ranný Daily Gameplan (vrátane ES, NQ, GC, CL)...")
        gp_text = generate_daily_gameplan(events, all_news)
        send_discord_embed(
            title=f"🧭 DAILY GAMEPLAN | {now_local.strftime('%d.%m.%Y')} (Forex & ES, NQ, GC, CL)",
            description=gp_text,
            color=10181046,
        )
        save_to_history(gameplan_key)
        time.sleep(3)

    for ev in events:
        base_id = f"{ev.get('date')}_{ev.get('country')}_{ev.get('title')}"
        actual_val = (ev.get("actual") or "").strip()
        mins_until = ev.get("minutes_until", 999)
        is_high = ev.get("impact") == "High"

        ks_key = f"{base_id}_KILLSWITCH"
        if is_high and not actual_val and 0 < mins_until <= 25 and ks_key not in sent_records:
            print(f"[{now_local.strftime('%H:%M:%S')}] Posielam Kill-Switch alert pre {ev.get('title')}...")
            extra_futures = ""
            if ev.get("country") == "USD" or "oil" in ev.get("title", "").lower():
                extra_futures = "\n• Zvýšená opatrnosť aj na futures inštrumentoch **ES, NQ, GC a CL**"
            ks_desc = (
                f"⚠️ **POZOR – BLÍŽI SA VYSOKÁ VOLATILITA (za cca {int(mins_until)} min)**\n\n"
                f"O **{ev.get('local_time')} SEČ** sa zverejňuje červená udalosť **[{ev.get('country')}] {ev.get('title')}**.\n"
                f"• Skontrolujte otvorené intraday pozície na pároch s **{ev.get('country')}**{extra_futures}\n"
                f"• Zvážte posunutie Stop-Loss na BE alebo čiastočný výber zisku kvôli riziku roztiahnutia spreadov."
            )
            send_discord_embed(
                title=f"🚨 KILL-SWITCH ALERT | [{ev.get('country')}] {ev.get('title')} o {ev.get('local_time')}",
                description=ks_desc,
                color=15158332,
            )
            save_to_history(ks_key)
            time.sleep(2)

        if actual_val:
            record_key = f"{base_id}_RESULT"
            is_result = True
        else:
            record_key = f"{base_id}_PREVIEW"
            is_result = False

        if record_key in sent_records:
            continue

        status_label = "VÝSLEDOK" if is_result else "PREVIEW"
        print(f"[{now_local.strftime('%H:%M:%S')}] Spracovávam [{status_label}]: [{ev.get('country')}] {ev.get('title')}")

        related_news = find_related_news(ev.get("country", ""), ev.get("title", ""), all_news)
        print(f"   -> Nájdených súvisiacich článkov: {len(related_news)}")
        analysis = analyze_event_with_gemini(ev, related_news, is_result_update=is_result)

        color = 15158332 if is_high else 15105570
        badge = "🔴 VYSOKÁ PRIORITA" if is_high else "🟠 STREDNÁ PRIORITA"
        forecast = ev.get("forecast") or "-"
        previous = ev.get("previous") or "-"

        if is_result:
            embed_title = f"📊 VÝSLEDOK | [{ev.get('country')}] {ev.get('title')}"
            stats_line = f"**{badge}** | **Actual:** `{actual_val}` | Forecast: `{forecast}` | Previous: `{previous}`"
        else:
            embed_title = f"⏰ {ev.get('local_time')} SEČ | [{ev.get('country')}] {ev.get('title')}"
            stats_line = f"**{badge}** | Forecast: `{forecast}` | Previous: `{previous}`"

        news_links_block = ""
        if related_news:
            links = [f"• [{n['title']}]({n['url']})" for n in related_news]
            news_links_block = "\n\n📰 **Súvisiace články:**\n" + "\n".join(links)

        send_discord_embed(
            title=embed_title,
            description=f"{stats_line}\n\n{analysis}{news_links_block}",
            color=color,
        )
        save_to_history(record_key)
        print(f"[{now_local.strftime('%H:%M:%S')}] Úspešne odoslané na Discord!")
        time.sleep(3)


def main():
    print(f"=== {__project__} v{__version__} (Autor: {__author__}) spustený na pozadí ===")
    print(f"Sledované meny: {', '.join(sorted(TARGET_CURRENCIES))}")
    print(f"Sledované inštrumenty: {', '.join(TRACKED_INSTRUMENTS)}")
    print(f"Interval kontroly: každých {CHECK_INTERVAL_SECONDS // 60} minút. Ukončenie cez Ctrl+C.")
    while True:
        try:
            run_check_cycle()
        except Exception as e:
            print(f"[{datetime.now().strftime('%H:%M:%S')}] Chyba v cykle (skúsim znova v ďalšom intervale): {e}")
        time.sleep(CHECK_INTERVAL_SECONDS)


if __name__ == "__main__":
    main()
