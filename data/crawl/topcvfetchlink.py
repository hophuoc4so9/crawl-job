import os
import sys

# ==============================================================================
# 🛠️ FIX LỖI SSL: PHƯƠNG ÁN GÁN CỨNG (FORCE OVERRIDE)
# ==============================================================================
# Đoạn này phải đặt TRƯỚC khi import requests để đảm bảo ăn cấu hình
try:
    import certifi
    # Gán thẳng đường dẫn chứng chỉ chuẩn của Python vào biến môi trường
    os.environ['REQUESTS_CA_BUNDLE'] = certifi.where()
    os.environ['SSL_CERT_FILE'] = certifi.where()
    print(f"✅ Đã fix SSL Path thành: {certifi.where()}")
except ImportError:
    print("⚠️ Chưa cài certifi. Hãy chạy: pip install certifi")
    # Fallback nếu không có certifi (xóa biến sai đi)
    os.environ.pop('REQUESTS_CA_BUNDLE', None)
    os.environ.pop('SSL_CERT_FILE', None)

# Bây giờ mới import các thư viện khác
import requests
from bs4 import BeautifulSoup
import time
import random
import json
import csv
import concurrent.futures

# ==============================================================================
# CẤU HÌNH (CONFIGURATION)
# ==============================================================================

BASE_LIST_URL = "https://www.topcv.vn/tim-viec-lam-moi-nhat?page={}"
MAX_PAGES = 200      
MAX_WORKERS = 2      
OUTPUT_JSON = "topcv_full_data.json"
OUTPUT_CSV = "topcv_full_data.csv"
PROXY_LIST = []

headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.5",
    "Referer": "https://www.google.com/",
    "Connection": "keep-alive",
}

# ==============================================================================
# CÁC HÀM HỖ TRỢ
# ==============================================================================

def get_existing_urls():
    """Đọc file CSV để lấy danh sách URL đã crawl"""
    existing_urls = set()
    if os.path.exists(OUTPUT_CSV):
        try:
            with open(OUTPUT_CSV, 'r', encoding='utf-8-sig') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    if row.get("url"):
                        existing_urls.add(row["url"].strip())
            print(f"📦 Đã tìm thấy {len(existing_urls)} job trong dữ liệu cũ.")
        except Exception as e:
            print(f"⚠️ Không đọc được file CSV cũ: {e}")
    return existing_urls

def get_proxy():
    if PROXY_LIST:
        proxy_url = random.choice(PROXY_LIST)
        return {"http": proxy_url, "https": proxy_url}
    return None

def get_request(url, context=""):
    retries = 0
    max_retries = 5 
    
    while retries < max_retries:
        try:
            proxies = get_proxy()
            # verify=True là mặc định, nhưng nhờ đoạn os.environ ở trên nó sẽ trỏ đúng file
            r = requests.get(url, headers=headers, proxies=proxies, timeout=20)
            
            if r.status_code == 429:
                wait_time = random.uniform(20, 40) + (retries * 5)
                print(f"   ⚠️ [{context}] 429 Too Many Requests -> Đợi {wait_time:.1f}s...")
                time.sleep(wait_time)
                retries += 1
                continue
            
            if r.status_code == 200:
                return r
            
            print(f"   ❌ [{context}] Lỗi HTTP {r.status_code}")
            retries += 1
            time.sleep(3)

        except requests.exceptions.SSLError as ssl_err:
             # Nếu vẫn lỗi SSL thì thử tắt verify (Backup plan)
            print(f"   ⚠️ [{context}] Lỗi SSL, đang thử bypass verify... ({str(ssl_err)[:50]})")
            try:
                r = requests.get(url, headers=headers, proxies=proxies, timeout=20, verify=False)
                if r.status_code == 200: return r
            except:
                pass
            retries += 1
            time.sleep(3)

        except Exception as e:
            print(f"   ❌ [{context}] Lỗi kết nối: {str(e)[:100]}...")
            retries += 1
            time.sleep(3)
            
    return None

def clean_text(element):
    if not element: return ""
    return element.get_text(separator=" ", strip=True)

def parse_job_detail(url):
    r = get_request(url, context="Job Detail")
    if not r: return None

    soup = BeautifulSoup(r.text, "html.parser")
    job_data = {
        "url": url,
        "title": "", "company": "", "salary": "", "location": "", 
        "experience": "", "deadline": "",
        "tags_requirement": "", "tags_benefit": "", "tags_specialization": "",
        "description": "", "requirement": "", "benefit": ""
    }

    try:
        title_tag = soup.select_one(".job-detail__info--title")
        if title_tag: job_data["title"] = clean_text(title_tag)

        company_tag = soup.select_one(".job-detail__company--information-item.company-name .name")
        if company_tag: job_data["company"] = clean_text(company_tag)

        sections = soup.select(".job-detail__info--section")
        for section in sections:
            label = section.select_one(".job-detail__info--section-content-title")
            value = section.select_one(".job-detail__info--section-content-value")
            if label and value:
                l_text = clean_text(label)
                v_text = clean_text(value)
                if "Mức lương" in l_text: job_data["salary"] = v_text
                elif "Địa điểm" in l_text: job_data["location"] = v_text
                elif "Kinh nghiệm" in l_text: job_data["experience"] = v_text

        deadline_tag = soup.select_one(".job-detail__info--deadline")
        if deadline_tag: job_data["deadline"] = clean_text(deadline_tag)

        desc_items = soup.select(".job-description__item")
        for item in desc_items:
            header = item.find("h3")
            if not header: continue
            header_text = clean_text(header)
            content_div = item.select_one(".job-description__item--content")
            if content_div:
                content_text = content_div.get_text(separator="\n", strip=True)
                if "Mô tả công việc" in header_text: job_data["description"] = content_text
                elif "Yêu cầu ứng viên" in header_text: job_data["requirement"] = content_text
                elif "Quyền lợi" in header_text: job_data["benefit"] = content_text

        tags_container = soup.select_one(".job-tags")
        if tags_container:
            groups = tags_container.select(".job-tags__group")
            for group in groups:
                name_tag = group.select_one(".job-tags__group-name")
                if not name_tag: continue
                group_name = clean_text(name_tag).replace(":", "")
                tag_items = group.select(".job-tags__group-list-tag-scroll .item.search-from-tag")
                tag_list = [clean_text(t) for t in tag_items]
                tag_string = "; ".join(tag_list)
                if "Yêu cầu" in group_name: job_data["tags_requirement"] = tag_string
                elif "Quyền lợi" in group_name: job_data["tags_benefit"] = tag_string
                elif "Chuyên môn" in group_name: job_data["tags_specialization"] = tag_string

    except Exception as e:
        print(f"   ⚠️ Lỗi parse HTML tại {url}: {e}")

    return job_data

def save_to_file(data_list):
    if not data_list: return
    
    file_exists = os.path.exists(OUTPUT_CSV)
    with open(OUTPUT_CSV, 'a', newline='', encoding='utf-8-sig') as f:
        writer = csv.DictWriter(f, fieldnames=[
            "title", "company", "salary", "location", "experience", 
            "deadline", "url", 
            "tags_requirement", "tags_benefit", "tags_specialization",
            "description", "requirement", "benefit"
        ])
        if not file_exists: writer.writeheader()
        writer.writerows(data_list)
        
    current_data = []
    if os.path.exists(OUTPUT_JSON):
        try:
            with open(OUTPUT_JSON, 'r', encoding='utf-8') as f:
                current_data = json.load(f)
        except: current_data = []
    
    current_data.extend(data_list)
    with open(OUTPUT_JSON, 'w', encoding='utf-8') as f:
        json.dump(current_data, f, ensure_ascii=False, indent=4)

# ==============================================================================
# MAIN PROGRAM
# ==============================================================================

def main():
    print("="*50)
    print(f"🚀 BẮT ĐẦU CRAWL TOPCV (STRONG SSL FIX)")
    print(f"📄 Số trang: {MAX_PAGES} | ⚡ Workers: {MAX_WORKERS}")
    print("="*50)
    
    existing_urls = get_existing_urls()
    total_jobs_crawled = 0

    for page in range(1, MAX_PAGES + 1):
        print(f"\n[Page {page}/{MAX_PAGES}] Đang lấy danh sách...")
        
        r = get_request(BASE_LIST_URL.format(page), context=f"List Page {page}")
        if not r: 
            print(f"   ⏩ Bỏ qua Page {page}")
            continue

        soup = BeautifulSoup(r.text, "html.parser")
        raw_links = [a['href'] for a in soup.find_all("a", href=True)]
        
        job_links = []
        skipped = 0
        for link in raw_links:
            if not link.startswith("http"): link = "https://www.topcv.vn" + link
            if link.startswith("https://www.topcv.vn/viec-lam/") and link != "https://www.topcv.vn/viec-lam/":
                clean_link = link.split('?')[0]
                if clean_link in existing_urls: skipped += 1
                elif clean_link not in job_links: job_links.append(clean_link)
        
        if skipped > 0: print(f"   ⏭️  Đã bỏ qua {skipped} jobs trùng.")
        if not job_links:
            print("   ⚠️ Không có job mới.")
            continue
            
        print(f"   ✔️ Tìm thấy {len(job_links)} jobs mới. Downloading...")

        page_results = []
        with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
            future_to_url = {executor.submit(parse_job_detail, url): url for url in job_links}
            for i, future in enumerate(concurrent.futures.as_completed(future_to_url)):
                url = future_to_url[future]
                try:
                    data = future.result()
                    if data:
                        page_results.append(data)
                        existing_urls.add(url)
                        print(f"      ✅ [{i+1}/{len(job_links)}] {data.get('title', 'Unknown')[:30]}...")
                    else:
                        print(f"      ❌ Failed: {url}")
                except: pass
                time.sleep(1)

        if page_results:
            save_to_file(page_results)
            total_jobs_crawled += len(page_results)
            print(f"   💾 Saved {len(page_results)} jobs.")
        
        time.sleep(random.uniform(3, 5))

    print(f"\n🎉 DONE! Tổng cộng: {total_jobs_crawled} jobs.")

if __name__ == "__main__":
    main()