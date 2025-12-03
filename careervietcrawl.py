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

# URL tìm kiếm của CareerViet (trang {0}, {1}...)
BASE_LIST_URL = "https://careerviet.vn/viec-lam/tat-ca-viec-lam-trang-{}-vi.html"

# Số trang muốn quét (Chạy Full 1000 trang)
MAX_PAGES = 1000

# Số luồng (Để thấp để an toàn)
MAX_WORKERS = 2

OUTPUT_JSON = "careerviet_data.json"
OUTPUT_CSV = "careerviet_data.csv"

# Headers giả lập trình duyệt xịn để tránh bị chặn 403
headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
    "Accept-Language": "vi-VN,vi;q=0.9,en-US;q=0.8,en;q=0.7",
    "Referer": "https://www.google.com/",
    "Upgrade-Insecure-Requests": "1",
    "Connection": "keep-alive",
}

# ==============================================================================
# HÀM HỖ TRỢ
# ==============================================================================

def get_request(url, context=""):
    retries = 0
    max_retries = 5
    while retries < max_retries:
        try:
            r = requests.get(url, headers=headers, timeout=20)
            
            if r.status_code == 429:
                wait_time = random.uniform(20, 40)
                print(f"   ⚠️ [{context}] 429 Too Many Requests -> Đợi {wait_time:.1f}s...")
                time.sleep(wait_time)
                retries += 1
                continue
            
            if r.status_code == 403:
                print(f"   🚫 [{context}] 403 Forbidden -> Đợi 10s...")
                time.sleep(10)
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
    if not element: return ""
    return element.get_text(separator=" ", strip=True)

def get_content_text(element):
    if not element: return ""
    text = element.get_text(separator="\n", strip=True)
    lines = [line.strip() for line in text.split('\n') if line.strip()]
    return "\n".join(lines)

def parse_job_detail(url):
    """Phân tích chi tiết một trang Job CareerViet (Hỗ trợ đa cấu trúc)"""
    r = get_request(url, context="Job Detail")
    if not r: return None

    soup = BeautifulSoup(r.text, "html.parser")
    job_data = {
        "url": url,
        "title": "", "company": "", "salary": "", "location": "",
        "experience": "", "deadline": "",
        "industry": "", "field": "", 
        "description": "", "requirement": "", "benefit": "",
        "degree": "", "age": "", "other_info": ""
    }

    try:
        # --- XÁC ĐỊNH LOẠI CẤU TRÚC TRANG ---
        is_template_04 = soup.select_one(".template.template04") is not None

        if is_template_04:
            # === XỬ LÝ CẤU TRÚC TEMPLATE 04 (Mới phát hiện) ===
            
            # 1. Tiêu đề (trong .head-template .title h1)
            title_tag = soup.select_one(".head-template .title h1")
            if title_tag: job_data["title"] = clean_text(title_tag)

            # 2. Tên công ty (trong .head-template .cpn-name a)
            comp_tag = soup.select_one(".head-template .cpn-name a")
            if comp_tag: job_data["company"] = clean_text(comp_tag)

            # 3. Lương (trong .head-template .salary)
            salary_tag = soup.select_one(".head-template .salary")
            if salary_tag: 
                # Lương: Cạnh tranh -> Cạnh tranh
                raw_salary = clean_text(salary_tag)
                job_data["salary"] = raw_salary.replace("Lương:", "").strip()

            # 4. Thông tin chi tiết (Nằm trong bảng table ở .bottom-template)
            # Chúng ta duyệt qua các dòng tr của bảng
            rows = soup.select(".bottom-template .table tr")
            for row in rows:
                name_td = row.select_one("td.name")
                content_td = row.select_one("td.content")
                
                if name_td and content_td:
                    label = clean_text(name_td).lower()
                    value = clean_text(content_td)
                    
                    if "địa điểm" in label: job_data["location"] = value
                    elif "kinh nghiệm" in label: job_data["experience"] = value
                    elif "hết hạn nộp" in label: job_data["deadline"] = value
                    elif "ngành nghề" in label: job_data["industry"] = value
                    elif "cấp bậc" in label: job_data["other_info"] += f"Cấp bậc: {value}; "
                    elif "hình thức" in label: job_data["other_info"] += f"Hình thức: {value}; "

            # 5. Nội dung chính (Mô tả, Yêu cầu, Phúc lợi)
            # Nằm trong các thẻ .detail-row hoặc .full-content
            # Cấu trúc thường là: .title-icon + .content
            detail_rows = soup.select(".bottom-template .detail-row, .bottom-template .full-content")
            for row in detail_rows:
                title_tag = row.select_one(".detail-title") # hoặc .title
                if not title_tag: title_tag = row.select_one(".title") # Fallback
                
                if not title_tag: continue
                
                header_text = clean_text(title_tag).lower()
                
                # Nội dung thường nằm trong .content
                content_div = row.select_one(".content")
                # Nếu không có .content (ví dụ Mô tả công việc nằm trực tiếp), lấy cha
                if not content_div: content_div = row 

                content = get_content_text(content_div)
                # Xóa tiêu đề khỏi nội dung
                content = content.replace(get_content_text(title_tag), "").strip()

                if "mô tả" in header_text:
                    job_data["description"] = content
                elif "yêu cầu" in header_text:
                    job_data["requirement"] = content
                elif "phúc lợi" in header_text:
                    job_data["benefit"] = content
                elif "thông tin khác" in header_text:
                     # Xử lý bằng cấp, độ tuổi trong thông tin khác
                     list_items = row.find_all("li")
                     for li in list_items:
                        li_text = clean_text(li)
                        if "Bằng cấp:" in li_text: job_data["degree"] = li_text.replace("Bằng cấp:", "").strip()
                        elif "Độ tuổi:" in li_text: job_data["age"] = li_text.replace("Độ tuổi:", "").strip()
        
        else:
            # === XỬ LÝ CẤU TRÚC CHUẨN (Standard Layout) ===
            
            # 1. Tiêu đề
            title_tag = soup.select_one("h1.title")
            if title_tag: job_data["title"] = clean_text(title_tag)

            # 2. Tên công ty
            comp_tag = soup.select_one(".company-name")
            if comp_tag: 
                job_data["company"] = clean_text(comp_tag)
            else:
                # Fallback: Tìm trong breadcrumb
                breadcrumbs = soup.select(".breadcrumb a")
                if len(breadcrumbs) > 2:
                    job_data["company"] = clean_text(breadcrumbs[2])
                else:
                     # Fallback 2: Cấu trúc h2.cpn-name
                    comp_tag_2 = soup.select_one("h2.cpn-name a.job-company-name")
                    if comp_tag_2: job_data["company"] = clean_text(comp_tag_2)

            # 3. Các thông tin cơ bản (Lương, Địa điểm...) dùng icon
            salary_icon = soup.select_one(".fa-usd")
            if salary_icon:
                parent_li = salary_icon.find_parent("li")
                if parent_li:
                    val = parent_li.find("p")
                    if val: job_data["salary"] = clean_text(val)

            loc_icon = soup.select_one(".map p")
            if loc_icon: job_data["location"] = clean_text(loc_icon)
            
            exp_icon = soup.select_one(".fa-briefcase")
            if exp_icon:
                parent_li = exp_icon.find_parent("li")
                if parent_li:
                    val = parent_li.find("p")
                    if val: job_data["experience"] = clean_text(val)

            dead_icon = soup.select_one(".mdi-calendar-check")
            if dead_icon:
                parent_li = dead_icon.find_parent("li")
                if parent_li:
                    val = parent_li.find("p")
                    if val: job_data["deadline"] = clean_text(val)

            ind_icon = soup.select_one(".mdi-briefcase")
            if ind_icon:
                parent_li = ind_icon.find_parent("li")
                if parent_li:
                    val = parent_li.find("p")
                    if val: job_data["industry"] = clean_text(val)

            # 4. Nội dung chi tiết
            rows = soup.select(".detail-row")
            for row in rows:
                title_tag = row.select_one(".detail-title")
                if not title_tag: continue
                
                header_text = clean_text(title_tag).lower()
                content = get_content_text(row)
                content = content.replace(get_content_text(title_tag), "").strip()

                if "mô tả" in header_text:
                    job_data["description"] = content
                elif "yêu cầu" in header_text:
                    job_data["requirement"] = content
                elif "phúc lợi" in header_text:
                    welfare = row.select_one(".welfare-list")
                    if welfare: job_data["benefit"] = get_content_text(welfare)
                    else: job_data["benefit"] = content
                
                elif "thông tin khác" in header_text:
                    fck_div = row.select_one(".content_fck")
                    # Đôi khi class là .content thay vì .content_fck
                    if not fck_div: fck_div = row.select_one(".content")
                    
                    if fck_div:
                        list_items = fck_div.find_all("li")
                        other_info_list = []
                        for li in list_items:
                            li_text = clean_text(li)
                            if "Bằng cấp:" in li_text: job_data["degree"] = li_text.replace("Bằng cấp:", "").strip()
                            elif "Độ tuổi:" in li_text: job_data["age"] = li_text.replace("Độ tuổi:", "").strip()
                            elif "Lương:" in li_text and not job_data["salary"]: job_data["salary"] = li_text.replace("Lương:", "").strip()
                            else: other_info_list.append(li_text)
                        job_data["other_info"] = "; ".join(other_info_list)

    except Exception as e:
        print(f"   ⚠️ Lỗi parse HTML tại {url}: {e}")

    return job_data

def save_to_file(data_list):
    if not data_list: return
    
    if os.path.exists(OUTPUT_JSON):
        try:
            with open(OUTPUT_JSON, 'r', encoding='utf-8') as f:
                current = json.load(f)
        except: current = []
    else: current = []
    
    current.extend(data_list)
    with open(OUTPUT_JSON, 'w', encoding='utf-8') as f:
        json.dump(current, f, ensure_ascii=False, indent=4)

    file_exists = os.path.exists(OUTPUT_CSV)
    with open(OUTPUT_CSV, 'a', newline='', encoding='utf-8-sig') as f:
        writer = csv.DictWriter(f, fieldnames=[
            "title", "company", "salary", "location", "experience", 
            "deadline", "industry", "field",
            "degree", "age", "other_info", 
            "url", "description", "requirement", "benefit"
        ])
        if not file_exists: writer.writeheader()
        writer.writerows(data_list)

# ==============================================================================
# MAIN PROGRAM
# ==============================================================================

def main():
    print(f"🚀 BẮT ĐẦU CRAWL CAREERVIET ({MAX_PAGES} trang)...")
    
    total_jobs_crawled = 0

    for page in range(1, MAX_PAGES + 1):
        print(f"\n[Page {page}/{MAX_PAGES}] Đang quét danh sách...")
        
        r = get_request(BASE_LIST_URL.format(page), context=f"List Page {page}")
        if not r: continue

        soup = BeautifulSoup(r.text, "html.parser")
        
        link_tags = soup.select("a.job_link")
        
        job_links = []
        for tag in link_tags:
            href = tag.get('href')
            if href:
                if not href.startswith("http"):
                    href = "https://careerviet.vn" + href
                if href not in job_links:
                    job_links.append(href)
        
        if len(job_links) < 5:
            print(f"   🛑 Trang {page} chỉ có {len(job_links)} công việc (< 5). Dừng chương trình.")
            break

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
                        print(f"      ✅ [{i+1}/{len(job_links)}] {data.get('title', 'No Title')[:40]}...")
                    else:
                        print(f"      ❌ [{i+1}/{len(job_links)}] Thất bại: {url}")
                except Exception as exc:
                    print(f"      ❌ Lỗi: {exc}")
                
                time.sleep(random.uniform(2, 4))

        if page_results:
            save_to_file(page_results)
            total_jobs_crawled += len(page_results)
            print(f"   💾 Đã lưu thêm {len(page_results)} jobs.")
        
        time.sleep(random.uniform(5, 8))

    print("\n===== HOÀN THÀNH TOÀN BỘ =====")
    print(f"Tổng số công việc thu được: {total_jobs_crawled}")

if __name__ == "__main__":
    main()