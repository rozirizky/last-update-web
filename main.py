import gspread
from oauth2client.service_account import ServiceAccountCredentials
from last_update import PubDateScraper
import re
from datetime import datetime
from bs4 import BeautifulSoup
import requests
import logging
from dotenv import load_dotenv
import os

load_dotenv()

sheet_name = os.getenv("GOOGLE_SHEET_NAME")
cred_path = os.getenv("GOOGLE_CRED_PATH")
model_path = os.getenv("MODEL_PATH")
scraper = PubDateScraper(model_path)


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)
def full_link(url):
    link = url.lower()
    full = f"https://{link}/"
    return full

def is_domain(text):
    return bool(re.search(r"\.\w{2,}", str(text)))

def cari_link_indeks( base_url):
        html = requests.get(base_url)
        soup = BeautifulSoup(html.text , 'html.parser')
        hasil = []
        keywords = ['indeks', 'terbaru', 'terkini', 'latest', 'news','recent']

        for a in soup.find_all('a', href=True):
            href = a['href'].lower()
            teks = a.get_text(strip=True).lower()

            if any(k in href for k in keywords) or any(k in teks for k in keywords):
                full_url = href if href.startswith("http") else requests.compat.urljoin(base_url, href)
                hasil.append(full_url)

        return list(set(hasil))


def check_selisih(date1, date2):
    fmt = "%Y-%m-%d %H:%M:%S"
    dt1 = datetime.strptime(date1, fmt)
    dt2 = datetime.strptime(date2, fmt)
    
    diff = dt2 - dt1
    total_days = abs(diff.total_seconds()) / (24 * 3600)  
    
    logging.info("Selisih:", diff)
    
    if total_days <= 3:
        return "Sesuai last update"
    else:
        return "perlu pengecekan"

scope = ["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive"]
creds = ServiceAccountCredentials.from_json_keyfile_name(cred_path, scope)
client = gspread.authorize(creds)


sheet = client.open(sheet_name)
for a in range(0,5):
    worksheet = sheet.get_worksheet(a)
    logging.info(f"last update dari worksheet{worksheet.title}")
        
    data = worksheet.get_all_values()
    headers = data[0]

    try:
        col_idx = headers.index("Last Update Website") + 1  
        remark_idx = headers.index("Remark") + 1
    except ValueError:
        logging.error("Last Update Website tidak ditemukan.")

    for i, row in enumerate(data[1:], start=2):
        if len(row) < 4:  
            continue

        nama_media = row[2]
        pubdate = row[3]

        if not nama_media.strip():
            continue

        if is_domain(nama_media):
            url = full_link(nama_media)

            try:
                html = scraper.fetch_html(url)
                last_date = scraper.get_latest_pubdate(html, url)

                
                if isinstance(last_date, datetime):
                    last_date_str = last_date.strftime("%Y-%m-%d %H:%M:%S")
                elif isinstance(last_date, str) and last_date.strip() != "":
                    last_date_str = last_date
                else:
                    last_date_str = ""

                
                if not pubdate.strip() or last_date_str == "":
                    remark = "Perlu pengecekan"
                else:
                    remark = check_selisih(last_date_str, pubdate)

                
                worksheet.update_cell(i, col_idx, last_date_str)
                worksheet.update_cell(i, remark_idx, remark)

                logging.info(f"✅ {url} → {last_date_str} → {remark} ")

            except Exception as e:
                logging.error(f"⚠️ Gagal update {url}: {e}")
















