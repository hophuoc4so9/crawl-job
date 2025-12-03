import requests
from bs4 import BeautifulSoup
import time
import random
import json
import csv
import os
import concurrent.futures

# ==============================================================================
# CẤU HÌNH (CONFIGURATION)
# ==============================================================================

BASE_LIST_URL = "https://www.topcv.vn/tim-viec-lam-moi-nhat?page={}"
MAX_PAGES = 200      # Số trang muốn quét
MAX_WORKERS = 2      # Số luồng (Nên để 2 để tránh bị 429)
OUTPUT_JSON = "topcv_full_data.json"
OUTPUT_CSV = "topcv_full_data.csv"

# Danh sách Proxy (Nếu có)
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

        except Exception as e:
            print(f"   ❌ [{context}] Lỗi kết nối: {str(e)[:100]}...")
            retries += 1
            time.sleep(3)
            
    return None

def clean_text(element):
    """Hàm làm sạch text: Thêm dấu cách giữa các thẻ con để tránh dính chữ"""
    if not element:
        return ""
    # separator=" " giúp tách các thẻ span/div con bằng dấu cách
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
        # 1. Thông tin cơ bản (Dùng clean_text để sửa lỗi dính chữ)
        title_tag = soup.select_one(".job-detail__info--title")
        if title_tag: 
            job_data["title"] = clean_text(title_tag)

        company_tag = soup.select_one(".job-detail__company--information-item.company-name .name")
        if company_tag: 
            job_data["company"] = clean_text(company_tag)

        # 2. Header info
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

        # 3. Hạn nộp
        deadline_tag = soup.select_one(".job-detail__info--deadline")
        if deadline_tag: 
            # Lấy text có separator để tách chữ "Hạn nộp hồ sơ:" và ngày tháng
            raw_dl = clean_text(deadline_tag)
            # Xử lý cắt chuỗi thừa nếu cần (Tùy chọn)
            job_data["deadline"] = raw_dl

        # 4. Nội dung chi tiết (Giữ nguyên separator="\n" để xuống dòng đẹp)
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

        # 5. Tags
        tags_container = soup.select_one(".job-tags")
        if tags_container:
            groups = tags_container.select(".job-tags__group")
            for group in groups:
                name_tag = group.select_one(".job-tags__group-name")
                if not name_tag: continue
                group_name = clean_text(name_tag).replace(":", "")
                
                tag_items = group.select(".job-tags__group-list-tag-scroll .item.search-from-tag")
                # Dùng clean_text cho từng tag nhỏ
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

    # Lưu JSON
    if os.path.exists(OUTPUT_JSON):
        try:
            with open(OUTPUT_JSON, 'r', encoding='utf-8') as f:
                current_data = json.load(f)
        except:
            current_data = []
    else:
        current_data = []
    
    current_data.extend(data_list)
    with open(OUTPUT_JSON, 'w', encoding='utf-8') as f:
        json.dump(current_data, f, ensure_ascii=False, indent=4)

    # Lưu CSV
    file_exists = os.path.exists(OUTPUT_CSV)
    with open(OUTPUT_CSV, 'a', newline='', encoding='utf-8-sig') as f:
        writer = csv.DictWriter(f, fieldnames=[
            "title", "company", "salary", "location", "experience", 
            "deadline", "url", 
            "tags_requirement", "tags_benefit", "tags_specialization",
            "description", "requirement", "benefit"
        ])
        if not file_exists:
            writer.writeheader()
        writer.writerows(data_list)

# ==============================================================================
# MAIN PROGRAM
# ==============================================================================

def main():
    print("="*50)
    print(f"🚀 BẮT ĐẦU CRAWL TOPCV (FIX DÍNH CHỮ)")
    print(f"📄 Số trang dự kiến: {MAX_PAGES}")
    print(f"⚡ Số luồng (Workers): {MAX_WORKERS}")
    print("="*50)
    
    total_jobs_crawled = 0

    for page in range(1, MAX_PAGES + 1):
        print(f"\n[Page {page}/{MAX_PAGES}] Đang lấy danh sách công việc...")
        
        r = get_request(BASE_LIST_URL.format(page), context=f"List Page {page}")
        if not r: 
            print(f"   ⏩ Bỏ qua Page {page} do không truy cập được.")
            continue

        soup = BeautifulSoup(r.text, "html.parser")
        raw_links = [a['href'] for a in soup.find_all("a", href=True)]
        
        job_links = []
        for link in raw_links:
            if not link.startswith("http"): link = "https://www.topcv.vn" + link
            if link.startswith("https://www.topcv.vn/viec-lam/") and link != "https://www.topcv.vn/viec-lam/":
                clean_link = link.split('?')[0]
                if clean_link not in job_links:
                    job_links.append(clean_link)
        
        print(f"   ✔️ Tìm thấy {len(job_links)} công việc. Bắt đầu tải chi tiết...")

        page_results = []
        with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
            future_to_url = {executor.submit(parse_job_detail, url): url for url in job_links}
            
            for i, future in enumerate(concurrent.futures.as_completed(future_to_url)):
                url = future_to_url[future]
                try:
                    data = future.result()
                    if data:
                        page_results.append(data)
                        print(f"      ✅ [{i+1}/{len(job_links)}] {data.get('title', 'Unknown Title')[:40]}...")
                    else:
                        print(f"      ❌ [{i+1}/{len(job_links)}] Thất bại: {url}")
                except Exception as exc:
                    print(f"      ❌ Lỗi ngoại lệ: {exc}")
                
                time.sleep(random.uniform(2, 4))

        if page_results:
            save_to_file(page_results)
            total_jobs_crawled += len(page_results)
            print(f"   💾 Đã lưu {len(page_results)} công việc.")
        
        sleep_time = random.uniform(5, 8)
        print(f"   💤 Nghỉ {sleep_time:.1f}s...")
        time.sleep(sleep_time)

    print("\n" + "="*50)
    print(f"🎉 HOÀN THÀNH! Tổng cộng: {total_jobs_crawled} jobs")

if __name__ == "__main__":
    main()