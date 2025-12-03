import time
import random
import json
import csv
import os
from bs4 import BeautifulSoup
import undetected_chromedriver as uc
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

# ==============================================================================
# CẤU HÌNH (CONFIGURATION)
# ==============================================================================

BASE_LIST_URL = "https://timviec365.vn/tim-kiem?keyword=&page={}"
MAX_PAGES = 500  # Quét tối đa 500 trang
OUTPUT_JSON = "timviec365_selenium_data.json"
OUTPUT_CSV = "timviec365_selenium_data.csv"

# ==============================================================================
# HÀM HỖ TRỢ
# ==============================================================================

def setup_driver():
    """Sử dụng undetected_chromedriver để bypass Cloudflare"""
    options = uc.ChromeOptions()
    # options.add_argument("--headless") 
    options.add_argument("--disable-gpu")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-blink-features=AutomationControlled")
    
    prefs = {"profile.managed_default_content_settings.images": 2}
    options.add_experimental_option("prefs", prefs)

    # FIX LỖI VERSION: Sử dụng phiên bản Chrome hiện tại của máy (142)
    driver = uc.Chrome(options=options, use_subprocess=True, version_main=142) 
    return driver

def clean_text(element):
    """Làm sạch văn bản đơn giản"""
    if not element: return ""
    return element.get_text(separator=" ", strip=True)

def get_content_text(element):
    """
    Lấy nội dung văn bản chi tiết (Mô tả, Yêu cầu, Quyền lợi).
    Giữ lại dấu xuống dòng.
    """
    if not element: return ""
    text = element.get_text(separator="\n", strip=True)
    lines = [line.strip() for line in text.split('\n') if line.strip()]
    return "\n".join(lines)

def parse_html_content(html_content, url):
    """Phân tích HTML bằng BeautifulSoup"""
    soup = BeautifulSoup(html_content, "html.parser")
    job_data = {
        "url": url,
        "title": "", "company": "", "salary": "", "location": "",
        "experience": "", "deadline": "",
        "industry": "", "field": "", 
        "description": "", "requirement": "", "benefit": ""
    }

    try:
        # 1. Tiêu đề
        title_tag = soup.select_one("h1.com_post")
        if title_tag: job_data["title"] = clean_text(title_tag)

        # 2. Tên công ty
        comp_tag = soup.select_one(".com_name_text")
        if comp_tag: job_data["company"] = clean_text(comp_tag)

        # 3. Mức lương
        salary_tag = soup.select_one(".com_info .tag_red")
        if salary_tag: job_data["salary"] = clean_text(salary_tag)

        # 4. Địa chỉ chi tiết
        addr_tag = soup.select_one(".diachi")
        if addr_tag: job_data["location"] = clean_text(addr_tag)

        # 5. Hạn nộp
        dead_tag = soup.select_one(".new_han_nop_fetch")
        if dead_tag: job_data["deadline"] = clean_text(dead_tag)

        # 6. Ngành nghề & Lĩnh vực
        index_paras = soup.select("p.index")
        for p in index_paras:
            full_text = clean_text(p)
            value_tag = p.select_one("a.tag")
            if not value_tag: continue
            value_text = clean_text(value_tag)
            
            if "Ngành nghề" in full_text:
                job_data["industry"] = value_text
            elif "Lĩnh vực" in full_text:
                job_data["field"] = value_text

        # 7. Kinh nghiệm
        info_boxes = soup.select(".box_infor")
        for box in info_boxes:
            label = box.select_one(".item_if")
            if label and "Kinh nghiệm" in clean_text(label):
                val = box.select_one("span")
                if val: job_data["experience"] = clean_text(val)
                break

        # 8. Nội dung chi tiết
        blocks = soup.select(".mt_20")
        for block in blocks:
            header = block.find("h2")
            if not header: continue
            
            h_text = clean_text(header).lower()
            content_div = block.select_one(".text_content")
            
            if content_div:
                content_text = get_content_text(content_div)
                
                if "mô tả" in h_text:
                    job_data["description"] = content_text
                elif "yêu cầu" in h_text:
                    job_data["requirement"] = content_text
                elif "quyền lợi" in h_text:
                    job_data["benefit"] = content_text

    except Exception as e:
        print(f"   ⚠️ Lỗi parse tại {url}: {e}")

    return job_data

def save_to_file(data_list):
    if not data_list: return
    
    # Save JSON
    if os.path.exists(OUTPUT_JSON):
        try:
            with open(OUTPUT_JSON, 'r', encoding='utf-8') as f:
                current = json.load(f)
        except: current = []
    else: current = []
    
    current.extend(data_list)
    with open(OUTPUT_JSON, 'w', encoding='utf-8') as f:
        json.dump(current, f, ensure_ascii=False, indent=4)

    # Save CSV
    file_exists = os.path.exists(OUTPUT_CSV)
    with open(OUTPUT_CSV, 'a', newline='', encoding='utf-8-sig') as f:
        writer = csv.DictWriter(f, fieldnames=[
            "title", "company", "salary", "location", "experience", 
            "deadline", "industry", "field",
            "url", "description", "requirement", "benefit"
        ])
        if not file_exists: writer.writeheader()
        writer.writerows(data_list)

# ==============================================================================
# MAIN PROGRAM
# ==============================================================================

def main():
    print(f"🚀 BẮT ĐẦU CRAWL TIMVIEC365 (FULL RUN)...")
    print(f"📄 Mục tiêu: {MAX_PAGES} trang (Dừng nếu < 10 jobs/trang)")
    
    driver = None
    try:
        driver = setup_driver()
        
        for page in range(1, MAX_PAGES + 1):
            print(f"\n[Page {page}/{MAX_PAGES}] Đang truy cập danh sách...")
            
            url_list = BASE_LIST_URL.format(page)
            driver.get(url_list)
            
            # Đợi load trang danh sách
            time.sleep(random.uniform(5, 8))
            
            list_html = driver.page_source
            soup = BeautifulSoup(list_html, "html.parser")
            
            link_tags = soup.select("a.title_cate")
            
            job_links = []
            for tag in link_tags:
                href = tag.get('href')
                if href:
                    if not href.startswith("http"):
                        href = "https://timviec365.vn" + href
                    if href not in job_links:
                        job_links.append(href)
            
            # --- ĐIỀU KIỆN DỪNG ---
            if len(job_links) < 10:
                print(f"   🛑 Trang {page} chỉ có {len(job_links)} công việc (< 10). Dừng chương trình.")
                break
            
            print(f"   ✔️ Tìm thấy {len(job_links)} công việc. Bắt đầu tải chi tiết...")

            page_results = []
            # Chạy Full danh sách link tìm được
            for i, link in enumerate(job_links): 
                try:
                    driver.get(link)
                    
                    # Đợi tiêu đề xuất hiện
                    try:
                        WebDriverWait(driver, 15).until(
                            EC.presence_of_element_located((By.CLASS_NAME, "com_post"))
                        )
                    except:
                        pass

                    detail_html = driver.page_source
                    
                    # Kiểm tra Cloudflare
                    if "com_post" not in detail_html and "Cloudflare" in detail_html:
                         print(f"      ⚠️ Bị Cloudflare chặn tại {link}. Đang nghỉ 30s...")
                         time.sleep(30)
                         continue

                    data = parse_html_content(detail_html, link)
                    
                    if data and data.get("title"):
                        page_results.append(data)
                        print(f"      ✅ [{i+1}/{len(job_links)}] {data.get('title', 'No Title')[:30]}...")
                    else:
                        print(f"      ❌ [{i+1}/{len(job_links)}] Không lấy được dữ liệu")
                    
                    # Nghỉ ngẫu nhiên giữa các job
                    time.sleep(random.uniform(3, 6)) 
                    
                except Exception as ex:
                    print(f"      ❌ Lỗi crawl {link}: {ex}")

            if page_results:
                save_to_file(page_results)
                print(f"   💾 Đã lưu {len(page_results)} jobs vào file.")

    except Exception as e:
        print(f"❌ Lỗi chương trình: {e}")
    finally:
        if driver:
            print("🛑 Đóng trình duyệt...")
            driver.quit()

    print("\n===== HOÀN THÀNH =====")

if __name__ == "__main__":
    main()