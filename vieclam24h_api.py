import requests
from bs4 import BeautifulSoup
import json
import time
import random

# Cấu hình Header giả lập trình duyệt để tránh bị chặn
headers = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Referer': 'https://vieclam24h.vn/'
}

def get_job_links(page_num):
    """Hàm lấy danh sách link việc làm từ trang tìm kiếm"""
    url = f"https://vieclam24h.vn/tim-kiem-viec-lam-nhanh?ab_version=A&page={page_num}&request_from=search_result_web&sort_q=priority_max%2Cdesc"
    try:
        response = requests.get(url, headers=headers, timeout=10)
        if response.status_code != 200:
            print(f"Lỗi khi truy cập trang {page_num}: {response.status_code}")
            return []

        soup = BeautifulSoup(response.text, 'html.parser')
        
        # Tìm các thẻ a chứa class cụ thể như bạn cung cấp hoặc tìm theo cấu trúc chung
        # Class bạn cung cấp: "flex flex-col rounded-[8px]..." nằm bên trong thẻ a
        # Cách tốt nhất là tìm thẻ a có href chứa ".html" trong vùng danh sách
        job_links = []
        
        # Selector này tìm các thẻ a có chứa class đại diện cho 1 item (dựa trên cấu trúc NextJS/Tailwind của VL24h)
        # Lưu ý: Class có thể thay đổi, nên ta tìm thẻ a bao quanh div có class đặc trưng
        elements = soup.find_all('a', href=True)
        
        for el in elements:
            href = el['href']
            # Lọc link việc làm (thường chứa id số và .html)
            if '.html' in href and 'id' in href and 'search_id=' in href:
                full_link = href if href.startswith('http') else f"https://vieclam24h.vn{href}"
                job_links.append(full_link)
        
        # Loại bỏ trùng lặp
        return list(set(job_links))
    except Exception as e:
        print(f"Lỗi tại trang {page_num}: {e}")
        return []

def get_job_detail(url):
    """Hàm lấy dữ liệu chi tiết từ thẻ script __NEXT_DATA__"""
    try:
        response = requests.get(url, headers=headers, timeout=10)
        soup = BeautifulSoup(response.text, 'html.parser')

        # Tìm thẻ script chứa JSON
        script_tag = soup.find('script', id='__NEXT_DATA__', type='application/json')
        
        if script_tag:
            json_content = json.loads(script_tag.string)
            
            # Truy cập sâu vào cấu trúc JSON theo mẫu bạn cung cấp
            try:
                # Đường dẫn: props -> initialState -> api -> jobDetailHiddenContact -> data
                # Lưu ý: Đôi khi key có thể khác (ví dụ jobDetail), cần kiểm tra an toàn
                api_data = json_content.get('props', {}).get('initialState', {}).get('api', {})
                
                # Tìm key chứa dữ liệu chi tiết (thường là jobDetail hoặc jobDetailHiddenContact)
                job_data_raw = api_data.get('jobDetailHiddenContact', {}).get('data', {})
                
                if not job_data_raw:
                     job_data_raw = api_data.get('jobDetail', {}).get('data', {})

                if not job_data_raw:
                    return None

                # Trích xuất các trường thông tin cần thiết
                extracted_data = {
                    'id': job_data_raw.get('id'),
                    'title': job_data_raw.get('title'),
                    'employer_name': job_data_raw.get('employer_info', {}).get('name'),
                    'employer_address': job_data_raw.get('employer_info', {}).get('address'),
                    'salary_min': job_data_raw.get('salary_min'),
                    'salary_max': job_data_raw.get('salary_max'),
                    'province_ids': job_data_raw.get('province_ids'),
                    'contact_name': job_data_raw.get('contact_name'),
                    'description': job_data_raw.get('description_html'), # Lấy HTML để giữ định dạng
                    'benefits': job_data_raw.get('benefit_html'),
                    'requirements': job_data_raw.get('other_requirement_html'),
                    'url': url
                }
                return extracted_data
            except KeyError as e:
                print(f"Lỗi cấu trúc JSON tại {url}: {e}")
                return None
        else:
            print(f"Không tìm thấy __NEXT_DATA__ tại {url}")
            return None

    except Exception as e:
        print(f"Lỗi khi lấy chi tiết {url}: {e}")
        return None

# --- CHƯƠNG TRÌNH CHÍNH ---
def main():
    all_jobs_data = []
    
    # Chạy từ trang 1 đến 50
    for page in range(1, 51):
        print(f"--- Đang cào trang danh sách số: {page} ---")
        links = get_job_links(page)
        print(f"Tìm thấy {len(links)} việc làm trên trang {page}")
        
        for link in links:
            print(f" -> Đang lấy dữ liệu: {link}")
            job_detail = get_job_detail(link)
            
            if job_detail:
                all_jobs_data.append(job_detail)
                # In thử tiêu đề ra màn hình
                print(f"    + Đã lấy: {job_detail['title']} - {job_detail['employer_name']}")
            
            # Quan trọng: Nghỉ ngẫu nhiên từ 1-3 giây để tránh bị server chặn IP
            time.sleep(random.uniform(1, 3))
        
        # Lưu tạm dữ liệu sau mỗi trang (tuỳ chọn)
        
    # Lưu kết quả ra file JSON
    with open('vieclam24h_data.json', 'w', encoding='utf-8') as f:
        json.dump(all_jobs_data, f, ensure_ascii=False, indent=4)
    
    print(f"Hoàn thành! Tổng cộng {len(all_jobs_data)} việc làm đã được lưu.")

if __name__ == "__main__":
    main()