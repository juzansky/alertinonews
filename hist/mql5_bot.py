import os
import time
import requests
from curl_cffi import requests as cffi_requests
from bs4 import BeautifulSoup
from google import genai
from google.genai import types
from dotenv import load_dotenv

load_dotenv()

ARTICLES_URL = "https://mql5.com"
HISTORY_FILE = "sent_articles.txt"
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
DISCORD_WEBHOOK_URL = os.getenv("DISCORD_WEBHOOK_URL")

client = genai.Client(api_key=GEMINI_API_KEY)

def load_history():
    if os.path.exists(HISTORY_FILE):
        with open(HISTORY_FILE, "r", encoding="utf-8") as f:
            return set(f.read().splitlines())
    return set()

def save_to_history(url):
    with open(HISTORY_FILE, "a", encoding="utf-8") as f:
        f.write(url + "\n")

def get_latest_articles():
    """Stiahne stránku MQL5 Articles s odtlačkom reálneho Chrome prehliadača."""
    response = cffi_requests.get(ARTICLES_URL, impersonate="chrome", timeout=15)
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "html.parser")
    
    articles = []
    seen = set()
    
    for a in soup.find_all("a", href=True):
        href = a["href"]
        if href.startswith("/en/articles/") and href.split("/")[-1].isdigit():
            full_url = "https://mql5.com" + href
            title = a.get_text(strip=True)
            if full_url not in seen and len(title) > 10:
                seen.add(full_url)
                articles.append({"title": title, "link": full_url})
                
    return articles

def get_full_article_text(url):
    """Stiahne a vyčistí text konkrétneho článku z MQL5."""
    try:
        response = cffi_requests.get(url, impersonate="chrome", timeout=15)
        if response.status_code == 200:
            soup = BeautifulSoup(response.text, "html.parser")
            for tag in soup(["script", "style", "nav", "header", "footer"]):
                tag.decompose()
            text = soup.get_text(separator="\n", strip=True)
            if len(text) > 200:
                return text[:15000]
    except Exception as e:
        print(f"Chyba pri sťahovaní článku {url}: {e}")
    return ""

def summarize_with_gemini(title, content):
    """Pošle text do Google Gemini a vráti štruktúrovaný sumár."""
    system_prompt = (
        "Si skúsený algoritmický obchodník a MQL5 vývojár. Tvojou úlohou je zhrnúť článok z MQL5 "
        "do slovenčiny pre komunitu na Discorde. Použi prehľadné formátovanie (odrážky, tučné písmo). "
        "Štruktúra:\n"
        "1. **O čo ide:** (1-2 vety hlavnej myšlienky)\n"
        "2. **Kľúčové body:** (3 stručné odrážky)\n"
        "3. **Praktický prínos:** (1 veta, pre koho sa to hodí)\n"
        "Celý výstup musí mať maximálne 1200 znakov."
    )

    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=f"Názov: {title}\n\nObsah článku:\n{content}",
        config=types.GenerateContentConfig(
            system_instruction=system_prompt,
            temperature=0.3,
        ),
    )
    return response.text

def send_to_discord(title, summary, url):
    """Odošle správu na Discord ako pekný Embed."""
    payload = {
        "username": "MQL5 News Bot",
        "embeds": [
            {
                "title": title[:256],
                "url": url,
                "description": summary[:4000],
                "color": 3447003,
                "footer": {
                    "text": "Zdroj: MQL5.com | Spracované cez Gemini AI"
                }
            }
        ]
    }
    response = requests.post(DISCORD_WEBHOOK_URL, json=payload)
    response.raise_for_status()

def main():
    print("Kontrolujem najnovšie články na MQL5...")
    sent_urls = load_history()
    
    try:
        articles = get_latest_articles()
        print(f"Nájdených článkov na stránke: {len(articles)}")
    except Exception as e:
        print(f"Nepodarilo sa načítať stránku MQL5: {e}")
        return

    new_articles = [art for art in articles if art["link"] not in sent_urls]
    
    if not new_articles:
        print("Žiadne nové články.")
        return

    for art in reversed(new_articles[:3]):
        print(f"Spracovávam: {art['title']}")
        try:
            full_text = get_full_article_text(art["link"])
            if not full_text:
                print("Nepodarilo sa získať text článku, preskakujem.")
                continue
            summary = summarize_with_gemini(art["title"], full_text)
            send_to_discord(art["title"], summary, art["link"])
            save_to_history(art["link"])
            print("Úspešne odoslané na Discord!")
            time.sleep(3)
        except Exception as e:
            print(f"Chyba pri spracovaní '{art['title']}': {e}")

if __name__ == "__main__":
    main()