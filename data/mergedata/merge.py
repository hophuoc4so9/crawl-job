import json

# Tên file
file1 = "vieclam24h_data1.json"
file2 = "vieclam24h_data2.json"
output = "vieclam24h_data.json"

# Load dữ liệu từ 2 file
with open(file1, "r", encoding="utf-8") as f:
    data1 = json.load(f)

with open(file2, "r", encoding="utf-8") as f:
    data2 = json.load(f)

# Gộp + loại bỏ trùng theo url
merged = {}
for item in data1 + data2:
    url = item.get("url")
    if url:
        merged[url] = item   # nếu trùng url thì overwrite, đảm bảo unique

# Convert lại thành list
final_data = list(merged.values())

# Ghi ra file mới
with open(output, "w", encoding="utf-8") as f:
    json.dump(final_data, f, ensure_ascii=False, indent=4)

print(f"Đã gộp xong. Tổng số job: {len(final_data)}")
