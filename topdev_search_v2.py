import requests
import json
import time

BASE_URL = "https://api.topdev.vn/td/v2/jobs/search/v2"

PARAMS = {
    "page": 1,
    "ordering": "newest_refresh",
    "fields[job]": "id,title,salary,slug,company,expires,extra_skills,skills_str,skills_arr,skills_ids,job_types_str,job_levels_str,job_levels_arr,job_levels_ids,addresses,status_display,detail_url,job_url,salary,published,refreshed,applied,candidate,requirements_arr,packages,benefits,content,features,contract_types_ids,is_free,is_basic,is_basic_plus,is_distinction,level,contract_types_str,experiences_str,benefits_v2,services,job_category_id",
    "fields[company]": "tagline,addresses,skills_arr,industries_arr,industries_ids,industries_str,image_cover,image_galleries,num_job_openings,company_size,nationalities_str,skills_str,skills_ids,benefits,num_employees",
    "locale": "en_US"
}


def fetch_all_topdev_jobs():
    url = BASE_URL
    params = PARAMS.copy()

    all_jobs = []
    request_count = 0

    print("🚀 BẮT ĐẦU CRAWL TOPDEV /search/v2 ...")

    while True:
        try:
            response = requests.get(url, params=params, timeout=10)
            request_count += 1

            if response.status_code != 200:
                print(f"❌ HTTP ERROR {response.status_code}")
                break

            data = response.json()

        except Exception as e:
            print("❌ Lỗi request, retry sau 2s:", e)
            time.sleep(2)
            continue

        jobs = data.get("data", [])
        meta = data.get("meta", {})
        links = data.get("links", {})

        all_jobs.extend(jobs)

        print(f"Page {meta.get('current_page')} / {meta.get('last_page')} | +{len(jobs)} job | Tổng: {len(all_jobs)}")

        # Lấy URL next (an toàn nhất)
        next_url = links.get("next")

        if not next_url:
            break

        # next_url đã chứa đầy đủ query → không cần params nữa
        url = next_url
        params = {}   # tránh override query trong next_url

        time.sleep(0.25)  # tránh bị rate limit

    # Lưu file
    with open("topdev_search_v2.json", "w", encoding="utf-8") as f:
        json.dump(all_jobs, f, ensure_ascii=False, indent=4)

    print(f"\n🎉 HOÀN TẤT! Tổng job: {len(all_jobs)} | Tổng request: {request_count}")


fetch_all_topdev_jobs()
