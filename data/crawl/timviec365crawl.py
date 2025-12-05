import os
import sys

# ==============================================================================
# 🛠️ FIX LỖI SSL: ƯU TIÊN SỐ 1
# ==============================================================================
try:
    import certifi
    os.environ['REQUESTS_CA_BUNDLE'] = certifi.where()
    os.environ['SSL_CERT_FILE'] = certifi.where()
    print(f"✅ Đã fix cấu hình SSL: {certifi.where()}")
except ImportError:
    os.environ.pop('REQUESTS_CA_BUNDLE', None)
    os.environ.pop('SSL_CERT_FILE', None)
    print("⚠️ Chưa cài 'certifi', đã reset biến môi trường SSL.")

# ==============================================================================
# IMPORT SAU KHI FIX SSL
# ==============================================================================
import time
import random
import json
import csv
import shutil # Thư viện thao tác file an toàn
from bs4 import BeautifulSoup
import undetected_chromedriver as uc
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

# ==============================================================================
# CẤU HÌNH (CONFIGURATION)
# ==============================================================================

BASE_LIST_URL = "https://timviec365.vn/tim-kiem?keyword=&page={}&type_search=2"
START_PAGE = 1      
MAX_PAGES = 500      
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
    options.add_argument("--window-size=1280,720") # Set size để load trang ổn định hơn
    
    prefs = {"profile.managed_default_content_settings.images": 2}
    options.add_experimental_option("prefs", prefs)

    print("🔌 Đang khởi động Chrome Driver...")
    # Lưu ý: Nếu chrome tự update, hãy xóa tham số version_main hoặc cập nhật lại số
    try:
        driver = uc.Chrome(options=options, use_subprocess=True, version_main=142) 
    except Exception:
        print("⚠️ Version 142 không khớp, thử chạy chế độ tự động...")
        driver = uc.Chrome(options=options, use_subprocess=True)
        
    return driver

def clean_text(element):
    if not element: return ""
    return element.get_text(separator=" ", strip=True)

def get_content_text(element):
    if not element: return ""
    text = element.get_text(separator="\n", strip=True)
    lines = [line.strip() for line in text.split('\n') if line.strip()]
    return "\n".join(lines)

def load_existing_data():
    """Đọc file JSON cũ để lấy dữ liệu và danh sách URL"""
    existing_data = []
    seen_urls = set()
    
    if os.path.exists(OUTPUT_JSON):
        try:
            with open(OUTPUT_JSON, 'r', encoding='utf-8') as f:
                existing_data = json.load(f)
                for item in existing_data:
                    if item.get("url"):
                        seen_urls.add(item.get("url"))
            print(f"📦 Đã tìm thấy {len(existing_data)} job cũ trong file.")
        except Exception as e:
            print(f"⚠️ File JSON cũ lỗi hoặc rỗng, sẽ tạo mới: {e}")
            # Backup file lỗi nếu cần
            if os.path.getsize(OUTPUT_JSON) > 0:
                shutil.copy(OUTPUT_JSON, OUTPUT_JSON + ".bak")
    return existing_data, seen_urls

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
        title_tag = soup.select_one("h1.com_post")
        if title_tag: job_data["title"] = clean_text(title_tag)

        comp_tag = soup.select_one(".com_name_text")
        if comp_tag: job_data["company"] = clean_text(comp_tag)

        salary_tag = soup.select_one(".com_info .tag_red")
        if salary_tag: job_data["salary"] = clean_text(salary_tag)

        addr_tag = soup.select_one(".diachi")
        if addr_tag: job_data["location"] = clean_text(addr_tag)

        dead_tag = soup.select_one(".new_han_nop_fetch")
        if dead_tag: job_data["deadline"] = clean_text(dead_tag)

        index_paras = soup.select("p.index")
        for p in index_paras:
            full_text = clean_text(p)
            value_tag = p.select_one("a.tag")
            if not value_tag: continue
            value_text = clean_text(value_tag)
            
            if "Ngành nghề" in full_text: job_data["industry"] = value_text
            elif "Lĩnh vực" in full_text: job_data["field"] = value_text

        info_boxes = soup.select(".box_infor")
        for box in info_boxes:
            label = box.select_one(".item_if")
            if label and "Kinh nghiệm" in clean_text(label):
                val = box.select_one("span")
                if val: job_data["experience"] = clean_text(val)
                break

        blocks = soup.select(".mt_20")
        for block in blocks:
            header = block.find("h2")
            if not header: continue
            h_text = clean_text(header).lower()
            content_div = block.select_one(".text_content")
            
            if content_div:
                content_text = get_content_text(content_div)
                if "mô tả" in h_text: job_data["description"] = content_text
                elif "yêu cầu" in h_text: job_data["requirement"] = content_text
                elif "quyền lợi" in h_text: job_data["benefit"] = content_text

    except Exception as e:
        print(f"   ⚠️ Lỗi parse tại {url}: {e}")

    return job_data

def safe_save_data(new_data_list, all_data_list):
    """Lưu dữ liệu an toàn: Ghi đè list tổng vào JSON và append vào CSV"""
    if not new_data_list: return
    
    # 1. Lưu CSV (Append - Nối tiếp)
    file_exists = os.path.exists(OUTPUT_CSV)
    with open(OUTPUT_CSV, 'a', newline='', encoding='utf-8-sig') as f:
        writer = csv.DictWriter(f, fieldnames=[
            "title", "company", "salary", "location", "experience", 
            "deadline", "industry", "field",
            "url", "description", "requirement", "benefit"
        ])
        if not file_exists: writer.writeheader()
        writer.writerows(new_data_list)

    # 2. Lưu JSON (Safe Write - Ghi tạm rồi đổi tên)
    # Lưu ý: all_data_list chứa cả dữ liệu cũ + mới
    temp_file = OUTPUT_JSON + ".tmp"
    try:
        with open(temp_file, 'w', encoding='utf-8') as f:
            json.dump(all_data_list, f, ensure_ascii=False, indent=4)
        os.replace(temp_file, OUTPUT_JSON)
        return True
    except Exception as e:
        print(f"⚠️ Lỗi khi lưu file JSON: {e}")
        return False

# ==============================================================================
# MAIN PROGRAM
# ==============================================================================

def main():
    print(f"🚀 BẮT ĐẦU CRAWL TIMVIEC365 (SAFE MODE)")
    
    # 1. Tải toàn bộ dữ liệu cũ vào bộ nhớ
    all_jobs_data, seen_urls = load_existing_data()
    
    driver = None
    try:
        driver = setup_driver()
        
        for page in range(START_PAGE, MAX_PAGES + 1):
            print(f"\n[Page {page}/{MAX_PAGES}] Đang truy cập danh sách...")
            
            try:
                driver.get(BASE_LIST_URL.format(page))
                # Đợi element title_cate xuất hiện để chắc chắn trang load xong
                WebDriverWait(driver, 15).until(
                    EC.presence_of_element_located((By.CLASS_NAME, "title_cate"))
                )
            except Exception:
                print("   ⚠️ Load trang danh sách chậm hoặc lỗi. Thử lại sau 5s...")
                time.sleep(5)
            
            list_html = driver.page_source
            soup = BeautifulSoup(list_html, "html.parser")
            
            link_tags = soup.select("a.title_cate")
            
            # --- LỌC LINK TRÙNG LẶP ---
            job_links = []
            skipped_count = 0
            
            for tag in link_tags:
                href = tag.get('href')
                if href:
                    if not href.startswith("http"):
                        href = "https://timviec365.vn" + href
                    
                    if href in seen_urls:
                        skipped_count += 1
                        continue 
                    
                    if href not in job_links:
                        job_links.append(href)
            
            if skipped_count > 0:
                print(f"   ⏭️  Đã bỏ qua {skipped_count} job trùng lặp.")

            # --- KIỂM TRA ĐIỀU KIỆN DỪNG ---
            raw_links_count = len(link_tags)
            if raw_links_count < 1:
                print(f"   🛑 Trang {page} không có job nào. Có thể đã hết trang. Dừng.")
                break
            
            if len(job_links) == 0:
                print(f"   ⚠️ Trang {page} toàn link trùng. Chuyển trang tiếp...")
                continue

            print(f"   ✔️ Tìm thấy {len(job_links)} job MỚI. Bắt đầu tải chi tiết...")

            page_new_items = []
            
            for i, link in enumerate(job_links): 
                try:
                    driver.get(link)
                    
                    # Chờ nội dung load (hoặc phát hiện cloudflare)
                    try:
                        WebDriverWait(driver, 10).until(
                            EC.presence_of_element_located((By.CLASS_NAME, "com_post"))
                        )
                    except: pass # Hết time out thì cứ parse thử

                    detail_html = driver.page_source
                    
                    # Check Cloudflare
                    if "com_post" not in detail_html and ("Cloudflare" in detail_html or "Verify you are human" in detail_html):
                         print(f"      ⚠️ Bị Cloudflare chặn! Nghỉ 45s...")
                         time.sleep(45)
                         # Thử load lại 1 lần
                         driver.get(link)
                         time.sleep(5)
                         detail_html = driver.page_source

                    data = parse_html_content(detail_html, link)
                    
                    if data and data.get("title"):
                        page_new_items.append(data)
                        all_jobs_data.append(data) # Cập nhật vào list tổng
                        seen_urls.add(link)
                        print(f"      ✅ [{i+1}/{len(job_links)}] {data.get('title', 'No Title')[:30]}...")
                    else:
                        print(f"      ❌ [{i+1}/{len(job_links)}] Không lấy được data: {link}")
                    
                    time.sleep(random.uniform(3, 5)) 
                    
                except Exception as ex:
                    print(f"      ❌ Lỗi crawl {link}: {ex}")

            # Lưu file sau mỗi trang (Lưu ý: safe_save_data cần list mới để ghi csv, list tổng để ghi json)
            if page_new_items:
                safe_save_data(page_new_items, all_jobs_data)
                print(f"   💾 Đã lưu an toàn {len(page_new_items)} jobs.")

    except KeyboardInterrupt:
        print("\n⛔ Bạn đã dừng chương trình (Ctrl+C).")
        print("Dữ liệu đã được lưu an toàn.")
    except Exception as e:
        print(f"❌ Lỗi chương trình nghiêm trọng: {e}")
    finally:
        if driver:
            print("🛑 Đóng trình duyệt...")
            try: driver.quit()
            except: pass

    print("\n===== HOÀN THÀNH =====")
    print(f"Tổng số job hiện có: {len(all_jobs_data)}")

if __name__ == "__main__":
    main()