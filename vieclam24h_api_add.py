import os
import sys

# ==============================================================================
# 🛠️ FIX LỖI SSL: ƯU TIÊN SỐ 1 (ĐẶT ĐẦU FILE)
# ==============================================================================
# Đoạn này xử lý lỗi "invalid path: D:\Program Files\PostgreSQL..."
try:
    # Cố gắng import certifi để lấy đường dẫn chứng chỉ chuẩn
    import certifi
    os.environ['REQUESTS_CA_BUNDLE'] = certifi.where()
    os.environ['SSL_CERT_FILE'] = certifi.where()
    print(f"✅ Đã fix cấu hình SSL thành công: {certifi.where()}")
except ImportError:
    # Nếu chưa có certifi, xóa biến môi trường sai để requests tự tìm mặc định
    os.environ.pop('REQUESTS_CA_BUNDLE', None)
    os.environ.pop('SSL_CERT_FILE', None)
    print("⚠️ Không tìm thấy thư viện 'certifi', đã reset biến môi trường SSL.")

# ==============================================================================
# SAU KHI FIX SSL MỚI IMPORT CÁC THƯ VIỆN KHÁC
# ==============================================================================
import requests
from bs4 import BeautifulSoup
import json
import time
import random
import shutil # Thư viện để copy file backup

# --- CẤU HÌNH ---
FILE_NAME = 'E:/bigdata/vieclam24h_data.json'
START_PAGE = 1
END_PAGE = 1000 
BACKUP_THRESHOLD = 50 # Backup sau mỗi 50 trang

headers = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Referer': 'https://vieclam24h.vn/'
}

# --- HÀM HỖ TRỢ AN TOÀN ---
def safe_save_json(data, filename):
    """Lưu vào file .tmp trước rồi mới đổi tên để tránh hỏng file"""
    temp_file = filename + '.tmp'
    try:
        with open(temp_file, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=4)
        os.replace(temp_file, filename)
        return True
    except Exception as e:
        print(f"⚠️ LỖI KHI LƯU FILE: {e}")
        return False

def get_job_links(page_num):
    url = f"https://vieclam24h.vn/tim-kiem-viec-lam-nhanh?ab_version=A&page={page_num}&request_from=search_result_web&sort_q=priority_max%2Cdesc"
    try:
        # verify=True sẽ dùng đường dẫn SSL đã fix ở trên đầu file
        response = requests.get(url, headers=headers, timeout=20) 
        
        if response.status_code != 200:
            print(f"Lỗi truy cập trang {page_num}: HTTP {response.status_code}")
            return []
        
        soup = BeautifulSoup(response.text, 'html.parser')
        job_links = []
        elements = soup.find_all('a', href=True)
        
        for el in elements:
            href = el['href']
            if '.html' in href and 'id' in href and 'search_id=' in href:
                full_link = href if href.startswith('http') else f"https://vieclam24h.vn{href}"
                job_links.append(full_link)
        
        return list(set(job_links))
    except requests.exceptions.SSLError:
        print(f"❌ Vẫn lỗi SSL tại trang {page_num}. Đang thử tắt verify...")
        # Fallback cuối cùng: tắt kiểm tra SSL
        try:
            response = requests.get(url, headers=headers, timeout=20, verify=False)
            if response.status_code == 200:
                # Xử lý parse lại giống hệt đoạn trên nếu bypass thành công
                soup = BeautifulSoup(response.text, 'html.parser')
                job_links = []
                elements = soup.find_all('a', href=True)
                for el in elements:
                    href = el['href']
                    if '.html' in href and 'id' in href and 'search_id=' in href:
                        full_link = href if href.startswith('http') else f"https://vieclam24h.vn{href}"
                        job_links.append(full_link)
                return list(set(job_links))
        except:
            return []
        return []

    except Exception as e:
        print(f"Lỗi mạng tại trang {page_num}: {e}")
        return []

def get_job_detail(url):
    try:
        response = requests.get(url, headers=headers, timeout=20)
        soup = BeautifulSoup(response.text, 'html.parser')
        script_tag = soup.find('script', id='__NEXT_DATA__', type='application/json')
        
        if script_tag:
            json_content = json.loads(script_tag.string)
            try:
                api_data = json_content.get('props', {}).get('initialState', {}).get('api', {})
                job_data_raw = api_data.get('jobDetailHiddenContact', {}).get('data', {}) or api_data.get('jobDetail', {}).get('data', {})

                if not job_data_raw: return None

                return {
                    'id': job_data_raw.get('id'),
                    'title': job_data_raw.get('title'),
                    'employer_name': job_data_raw.get('employer_info', {}).get('name'),
                    'employer_address': job_data_raw.get('employer_info', {}).get('address'),
                    'salary_min': job_data_raw.get('salary_min'),
                    'salary_max': job_data_raw.get('salary_max'),
                    'province_ids': job_data_raw.get('province_ids'),
                    'description': job_data_raw.get('description_html'),
                    'benefits': job_data_raw.get('benefit_html'),
                    'requirements': job_data_raw.get('other_requirement_html'),
                    'url': url
                }
            except KeyError: return None
        return None
    except Exception as e:
        # print(f"Lỗi lấy chi tiết {url}: {e}") 
        return None

# --- MAIN ---
def main():
    print("="*50)
    print("🚀 BẮT ĐẦU CRAWL VIECLAM24H (FIXED SSL & SAFE MODE)")
    print("="*50)
    
    all_jobs_data = []
    existing_urls = set()

    # 1. ĐỌC DỮ LIỆU CŨ
    if os.path.exists(FILE_NAME):
        print(f"--- Đang tải dữ liệu cũ từ {FILE_NAME} ---")
        try:
            with open(FILE_NAME, 'r', encoding='utf-8') as f:
                all_jobs_data = json.load(f)
            
            for job in all_jobs_data:
                if 'url' in job: existing_urls.add(job['url'])
            
            print(f"✅ Đã tải thành công {len(all_jobs_data)} job cũ.")
        except json.JSONDecodeError:
            print("❌ File JSON cũ bị lỗi (corrupted).")
            shutil.copy(FILE_NAME, FILE_NAME + ".corrupted")
            print("   -> Đã backup file lỗi và sẽ tạo file mới.")
            all_jobs_data = []
        except Exception as e:
            print(f"❌ Lỗi đọc file: {e}")
            all_jobs_data = []

    # 2. VÒNG LẶP CHÍNH
    pages_processed_since_backup = 0
    
    for page in range(START_PAGE, END_PAGE + 1):
        print(f"\n--- 📄 Page {page} ---")
        links = get_job_links(page)
        
        if not links:
            print("   ⚠️ Không tìm thấy link, thử lại sau 3s...")
            time.sleep(3)
            continue
        
        count_new = 0
        
        for link in links:
            if link in existing_urls: continue

            job_detail = get_job_detail(link)
            if job_detail:
                all_jobs_data.append(job_detail)
                existing_urls.add(link)
                count_new += 1
                print(f"   + [Mới] {job_detail['title'][:40]}...")
            
            time.sleep(random.uniform(0.5, 1.5))
        
        print(f"--> Kết quả Page {page}: +{count_new} jobs.")

        if count_new > 0:
            safe_save_json(all_jobs_data, FILE_NAME)
            print(f"   💾 Đã lưu file an toàn.")
        
        pages_processed_since_backup += 1
        if pages_processed_since_backup >= BACKUP_THRESHOLD:
            shutil.copy(FILE_NAME, f"{FILE_NAME}.bak")
            print(f"   🛡️ Đã tạo backup định kỳ.")
            pages_processed_since_backup = 0

        time.sleep(random.uniform(2, 4))

    print(f"\n🎉 Hoàn thành! Tổng cộng: {len(all_jobs_data)} việc làm.")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n⛔ Bạn đã dừng chương trình bằng tay (Ctrl+C).")
        print("Dữ liệu đã được lưu an toàn.")