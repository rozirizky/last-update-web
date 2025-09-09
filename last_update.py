import re
import random
import joblib
import requests
import pandas as pd
import dateparser
from bs4 import BeautifulSoup
from datetime import datetime
from faker import Faker
import logging
from dotenv import load_dotenv
import os

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)
load_dotenv()
services = os.getenv("SERVICES", "").split(",")

class PubDateScraper:
    def __init__(self, model_path):
        self.services = [s+"?url=" for s in services]
        self.fake = Faker()
        self.model = joblib.load(model_path)
        logging.info("load model")
        
    def enrich_features(self,data):
        timezones = ['wib', 'wita', 'wit', 'utc', 'gmt']
        day_names = [
            'senin', 'selasa', 'rabu', 'kamis', 'jumat', 'sabtu', 'minggu',
            'monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday'
        ]

        for item in data:
            text = item.get("text", "").lower()

            item['has_timezone'] = int(any(tz in text for tz in timezones))
            item['ends_with_wib'] = int(text.endswith("wib"))
            item['num_words'] = len(text.split())
            item['contains_day_name'] = int(any(day in text for day in day_names))
            item['text_length'] = len(text)
            item['num_digits'] = sum(c.isdigit() for c in text)
            item['contains_year'] = int(bool(re.search(r'\b20\d{2}\b', text)))
        
            

        return data
    def get_fake_user(self):
        
        user_agents = [
            "Mozilla/5.0 (Windows NT 6.1; WOW64; rv:50.0) Gecko/20100101 Firefox/50.0",
            "Mozilla/5.0 (Windows NT 6.1; WOW64; rv:41.0) Gecko/20100101 Firefox/41.0",
            "Mozilla/5.0 (Windows NT 6.1; WOW64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/45.0.2454.101 Safari/537.36",
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/88.0.4324.182 Safari/537.36"
        ]
        referers = [
            "http://www.google.com",
            "http://www.bing.com",
            "http://www.yahoo.com"
        ]
        accept_languages = [
            "en-US,en;q=0.9",
            "id-ID,id;q=0.9,en-US;q=0.8,en;q=0.7"
        ]
        return {
            "User-Agent": random.choice(user_agents),
            "Referer": random.choice(referers),
            "Accept-Language": random.choice(accept_languages),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
            "Connection": "keep-alive",
            "X-Forwarded-For": self.fake.ipv4(),
            "From": self.fake.email()
        }

    def fetch_html(self, url):
        
        try:
            resp = requests.get(url, timeout=10)
            resp.raise_for_status()
            logging.info("berhasil tanpa header")
            return resp.text
        except requests.exceptions.RequestException as e:
            logging.error(f"Gagal tanpa header: {e}, mencoba ulang dengan header...")

        
        try:
            resp = requests.get(url, headers=self.get_fake_user(), timeout=10)
            resp.raise_for_status()
            logging.info("berhasil tanpa header")
            return resp.text
        except requests.exceptions.RequestException as e2:
            logging.error(f"⚠️ Masih gagal dengan header: {e2}, mencoba via services...")

        
        for service in self.services:
            try:
                service_url = service + url
                resp = requests.get(service_url, timeout=15)
                resp.raise_for_status()
                logging.info(f"Berhasil via service: {service}")
                return resp.text
            except requests.exceptions.RequestException as e3:
                logging.error(f" Gagal via service {service}: {e3}")

        logging.error("Semua metode gagal.")
        return None

    def extract_candidate_pubdates(self, soup, url):
        
        html_text = soup.get_text()
        total_length = len(html_text)
        pubdates = []

        keyword_attrs = ['date', 'time', 'published', 'tanggal', 'meta', 'datetime', 'detail']
        month_keywords = [
            'jan', 'january', 'feb', 'february', 'mar', 'march', 'apr', 'april',
            'may', 'jun', 'june', 'jul', 'july', 'aug', 'august',
            'sep', 'sept', 'september', 'oct', 'october', 'nov', 'november', 'dec', 'december',
            'januari', 'februari', 'maret', 'april', 'mei', 'juni', 'juli',
            'agustus', 'september', 'oktober', 'november', 'desember'
        ]
        patterns = [
            r'\d{4}-\d{2}-\d{2} \d{2}:\d{2}',
            r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z?',
            r'\d{1,2} \w+ \d{4},? ?\d{0,2}:?\d{0,2}',
            r'\d{1,2}/\d{1,2}/\d{4}',
            r'\w+ \d{1,2}, \d{4}',
            r'\d+ (menit|jam|hari|hours|minutes|days) yang? lalu',
            r'(yesterday|today|kemarin|sekarang)'
            r'^[A-z]+\,?\s\d{2}\s[A-z]+\s\d{4}\s?.\s?(\d{2}\:\d{2})?\s?([A-z]+)?'
        ]
        tags = ['class', 'id', 'name', 'itemprop', 'datetime', 'content', 'property','date']

        def attr_contains_keyword(attr):
            if not attr:
                return False
            if isinstance(attr, str):
                return any(k in attr.lower() for k in keyword_attrs)
            if isinstance(attr, (list, tuple)):
                return any(any(k in item.lower() for k in keyword_attrs) for item in attr)
            return False

        matches = soup.find_all(
            lambda tag: (tag.name == "meta" and attr_contains_keyword(tag.get('property')))
            or any(attr_contains_keyword(tag.get(attr)) for attr in tags)
        )

        for tag in matches:
            text = tag.get_text(separator=' ', strip=True)
            if len(text) > 30:
                continue
            for pattern in patterns:
                for match in re.findall(pattern, text, flags=re.IGNORECASE):
                    parsed = dateparser.parse(match, settings={"DATE_ORDER": "DMY", "RELATIVE_BASE": datetime.now()})
                    if not parsed:
                        continue
                    match_index = html_text.find(text)
                    pos = round(match_index / total_length, 3) if match_index >= 0 and total_length > 0 else 0
                    pubdates.append({
                        "url": url,
                        "text": text,
                        "tag": tag.name,
                        "attrs": dict(tag.attrs),
                        "position_in_html": pos,
                        "class_contains_date": int(attr_contains_keyword(tag.get("class"))),
                        "contains_year": int(bool(re.search(r'\b20\d{2}\b', text))),
                        "contains_month": int(any(m in text.lower() for m in month_keywords)),
                        "num_digits": sum(c.isdigit() for c in text),
                        "text_length": len(text),
                        "has_timezone": int(any(tz in text.lower() for tz in ['wib', 'wita', 'wit', 'utc', 'gmt'])),
                        "ends_with_wib": int(text.lower().strip().endswith("wib")),
                        "num_words": len(text.split()),
                        "contains_day_name": int(any(day in text.lower() for day in [
                            'senin','selasa','rabu','kamis','jumat','sabtu','minggu',
                            'monday','tuesday','wednesday','thursday','friday','saturday','sunday'
                        ]))
                    })
        return pubdates
    
    

    def predict_pubdate(self, soup, url):
        
        candidates = self.extract_candidate_pubdates(soup, url)
        if not candidates:
            logging.info("Tidak ada tanggal ditemukan.")
            return []
        candidates = self.enrich_features(candidates)
        df = pd.DataFrame(candidates)
        X = df[self.model.feature_names_in_]
        y_pred = self.model.predict(X)
        return [c for c, label in zip(candidates, y_pred) if label == 1]

    def get_latest_pubdate(self, html, url):
        
        soup = BeautifulSoup(html, "html.parser")
        preds = self.predict_pubdate(soup, url)
        dates = []
        for p in preds:
            parsed = dateparser.parse(
                p['text'],
                settings={"DATE_ORDER": "DMY", "RELATIVE_BASE": datetime.now()}
            )
            if parsed:
                dates.append(parsed)
        dates.pop(0)
        return max(dates) if dates else None

