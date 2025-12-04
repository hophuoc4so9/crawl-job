import os
import sys

# ==============================================================================
# 🛠️ FIX LỖI SSL (BẮT BUỘC PHẢI CÓ ĐOẠN NÀY ĐẦU TIÊN)
# ==============================================================================
try:
    import certifi
    os.environ['REQUESTS_CA_BUNDLE'] = certifi.where()
    os.environ['SSL_CERT_FILE'] = certifi.where()
    print(f"✅ Đã fix SSL Path thành công: {certifi.where()}")
except ImportError:
    os.environ.pop('REQUESTS_CA_BUNDLE', None)
    os.environ.pop('SSL_CERT_FILE', None)
    print("⚠️ Không có certifi, đã reset biến môi trường SSL.")

# ==============================================================================
# IMPORT SAU KHI FIX SSL
# ==============================================================================
import requests
import json
import time
import re
import shutil # Để backup file

# --- CẤU HÌNH ---
FILENAME = "vietnamworks_detailed_data.json"
SEARCH_URL = "https://ms.vietnamworks.com/job-search/v1.0/search"
NEXT_ACTION_ID = "8865038242dd498733cb87593d38493d504a6921" # ID này có thể thay đổi

# Header chung
search_headers = {
    "Accept": "*/*",
    "Accept-Language": "vi",
    "Content-Type": "application/json",
    "Origin": "https://www.vietnamworks.com",
    "Referer": "https://www.vietnamworks.com/",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
}

search_payload = {
    "userId": 0, "query": "", "filter": [], "ranges": [], "order": [],
    "hitsPerPage": 50, "page": 1, 
    "retrieveFields": ["jobTitle", "jobId", "jobUrl", "companyName", "jobLevel", "skills", "alias"],
    "summaryVersion": ""
}

# --- HÀM LƯU FILE AN TOÀN ---
def safe_save_json(data, filename):
    """Lưu vào file .tmp rồi mới đổi tên để tránh hỏng file khi crash"""
    temp_file = filename + '.tmp'
    try:
        with open(temp_file, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=4)
        os.replace(temp_file, filename)
    except Exception as e:
        print(f"⚠️ Lỗi khi lưu file: {e}")

def get_job_detail(job_id, job_url):
    print(f"   -> 🔍 Đang lấy chi tiết ID: {job_id}...")
    
    detail_headers = {
        'Accept': 'text/x-component',
        'Content-Type': 'text/plain;charset=UTF-8',
        'Next-Action': NEXT_ACTION_ID,
        'Referer': job_url,
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    }

    payload_str = json.dumps([job_id, "$undefined"])

    try:
        # verify=True nhờ đoạn code fix SSL ở đầu file
        response = requests.post(job_url, headers=detail_headers, data=payload_str, timeout=20)

        if response.status_code != 200:
            print(f"   ❌ Lỗi Detail API: Status {response.status_code}")
            return None

        # XỬ LÝ NEXT.JS STREAM (GIỮ NGUYÊN LOGIC CỦA BẠN)
        raw_text = response.text
        lines = raw_text.split('\n')
        job_detail_data = None

        for line in lines:
            if f'"jobId":{job_id}' in line and '"jobTitle":' in line:
                try:
                    json_start = line.find('{')
                    if json_start != -1:
                        json_str = line[json_start:]
                        job_detail_data = json.loads(json_str)
                        break
                except json.JSONDecodeError:
                    continue
        
        if job_detail_data:
            return job_detail_data
        else:
            print(f"   ⚠️ Không tìm thấy JSON hợp lệ trong response.")
            return None

    except Exception as e:
        print(f"   ❌ Exception: {e}")
        return None

def run_crawler_loop():
    print(f"🚀 BẮT ĐẦU CRAWL VIETNAMWORKS (SAFE MODE)")
    
    # 1. LOAD DATA CŨ
    all_crawled_jobs = []
    crawled_ids = set()
    
    if os.path.exists(FILENAME):
        try:
            with open(FILENAME, 'r', encoding='utf-8') as f:
                all_crawled_jobs = json.load(f)
            for job in all_crawled_jobs:
                if isinstance(job, dict) and 'jobId' in job:
                    crawled_ids.add(job['jobId'])
            print(f"📦 Đã load {len(all_crawled_jobs)} job cũ. Sẽ bỏ qua trùng lặp.")
        except:
            print("⚠️ File cũ lỗi, tạo mới.")
            shutil.copy(FILENAME, FILENAME + ".bak") # Backup cho chắc
            all_crawled_jobs = []

    current_page = 1
    
    try: # Bọc try-catch lớn để bắt Ctrl+C
        while True:
            print(f"\n📥 ĐANG TẢI LIST PAGE {current_page}...")
            search_payload["page"] = current_page
            
            try:
                response = requests.post(SEARCH_URL, headers=search_headers, json=search_payload, timeout=20)
                
                if response.status_code != 200:
                    print(f"❌ Lỗi API Search: {response.status_code}. Thử lại sau 5s...")
                    time.sleep(5)
                    continue

                data = response.json()
                if "data" not in data or not data["data"]:
                    print("⚠️ Hết job hoặc data rỗng. Dừng crawl.")
                    break

                jobs = data["data"]
                print(f"✅ Tìm thấy {len(jobs)} job. Bắt đầu xử lý...")
                
                new_jobs_count = 0

                for i, job_basic in enumerate(jobs):
                    job_id = job_basic.get("jobId")
                    job_title = job_basic.get("jobTitle")
                    job_url = job_basic.get("jobUrl")
                    alias = job_basic.get("alias")
                    
                    # Kiểm tra trùng lặp
                    if job_id in crawled_ids:
                        # print(f"   ⏭️ Bỏ qua ID {job_id} (Đã có)")
                        continue

                    # Tạo URL nếu thiếu
                    if not job_url and alias and job_id:
                        job_url = f"https://www.vietnamworks.com/{alias}-{job_id}-jv"
                    
                    if not job_url:
                        for value in job_basic.values():
                            if isinstance(value, str) and value.startswith("https://www.vietnamworks.com/"):
                                job_url = value
                                break
                    
                    if job_url and not job_url.startswith("http"):
                        job_url = f"https://www.vietnamworks.com{job_url}"

                    print(f"[{i+1}/{len(jobs)}] {job_title}") 

                    if job_url and job_id:
                        detail_data = get_job_detail(job_id, job_url)
                        
                        if detail_data:
                            all_crawled_jobs.append(detail_data)
                            crawled_ids.add(job_id)
                            new_jobs_count += 1
                        else:
                            print(f"   ⚠️ Không lấy được chi tiết ID: {job_id}")
                        
                        # Delay nhẹ
                        time.sleep(1.5)
                
                # LƯU FILE NGAY SAU MỖI TRANG (SAFE SAVE)
                if new_jobs_count > 0:
                    safe_save_json(all_crawled_jobs, FILENAME)
                    print(f"💾 Đã lưu thêm {new_jobs_count} job mới. Tổng: {len(all_crawled_jobs)}")
                
                current_page += 1
                time.sleep(2)

            except Exception as e:
                print(f"❌ Lỗi mạng ở Page {current_page}: {e}")
                time.sleep(5)
                continue

    except KeyboardInterrupt:
        print("\n⛔ Bạn đã dừng chương trình (Ctrl+C).")
        print(f"Dữ liệu an toàn. Tổng số job hiện có: {len(all_crawled_jobs)}")
        safe_save_json(all_crawled_jobs, FILENAME)

if __name__ == "__main__":
    run_crawler_loop()