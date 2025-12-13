# Phan Loai Nghe Nghiep Tieng Viet

## Tong quan
Du an thu thap ~35-40k tin tuyen dung tu TopCV, Vietnamworks, CareerViet, TimViec365, ViecLam24h, lam sach va hop nhat bang PySpark, tu dong gan nhan theo taxonomy 3 cap, sau do huan luyen mo hinh PhoBERT cho bai toan hierarchical multi-label classification.

## Cau truc thu muc
- [crawlmore](crawlmore): scripts crawl va tien xu ly bo sung (VD: gop JSON, kiem tra thieu taxonomy).
- [data](data): du lieu thô/da xu ly va cac script crawl goc (selenium va requests), ke ca version cong khai trong `data/crawl`.
- [Nhom3_Report-20251205T224654Z-3-001/Nhom3_Report](Nhom3_Report-20251205T224654Z-3-001/Nhom3_Report): notebook bao cao va du lieu mo phong huan luyen.
- [bert](bert): thu muc cho code mo hinh (khong du lieu kem theo trong snapshot nay).

## Quy trinh du lieu (tom tat)
1) Crawl taxonomy TopCV 3 cap bang Selenium: [data/crawl_taxonomy_tree.py](data/crawl_taxonomy_tree.py).
2) Crawl tin tuyen dung tu tung nguon trong [data/crawl](data/crawl) (VD `timviec365crawl.py`, `careervietcrawl.py`, `vietnamwork_fetchlink.py`, ...).
3) Hop nhat va loai bo trung lap JSON (theo URL) voi script don gian nhu [crawlmore/merge.py](crawlmore/merge.py).
4) Lam sach bang PySpark: chuan hoa schema, xoa HTML tags, concat truong van ban, drop duplicates, luu parquet/JSON.
5) Auto-labeling: dung Sentence-Transformers (sup-SimCSE Viet) de gan nhan taxonomy cap 2/3 theo nguong cosine.
6) Training: PhoBERT + BCEWithLogitsLoss, nguong suy dien ~0.4; danh gia Micro/Macro-F1.

## Yeu cau moi truong
- Python >= 3.9 (khuyen nghi 3.10).
- Java/Scala neu chay Spark local.
- Chrome + ChromeDriver cung version neu chay Selenium crawl taxonomy.
- Thu vien chinh: pyspark, selenium, beautifulsoup4, pandas, numpy, torch, transformers, sentence-transformers, scikit-learn, tqdm.

## Huong dan nhanh
### 1) Crawl taxonomy TopCV
```bash
python data/crawl_taxonomy_tree.py
```
Se tao `topcv_full_taxonomy.json` trong thu muc goc.

### 2) Crawl tung nguon
- Vao [data/crawl](data/crawl) chay script phu hop (co the can chinh sua cookies/headers). Vi du:
```bash
python data/crawl/careervietcrawl.py
python data/crawl/timviec365crawl.py
```
Ket qua o cac file JSON tuong ung.

### 3) Gop file JSON TopCV bo sung
```bash
cd crawlmore
python merge.py
```
Sinh `topcv_full_data.json` voi URL duy nhat.

### 4) Lam sach va hop nhat bang Spark
Viet Spark job doc cac file JSON (`careerviet_data.json`, `timviec365_selenium_data.json`, `topcv_full_data.json`, `vieclam24h_data.json`, `vietnamworks_detailed_data.json`) tu thu muc [data](data). Thao tac mau co the tham khao trong bao cao `[crawlmore/report.txt](crawlmore/report.txt)`.

### 5) Auto-labeling + Training
- Auto-labeling: dung embeddings Sentence-Transformers de tao vector cho taxonomy va job description, loc theo nguong 0.45.
- Training: PhoBERT base, max length 256, loss BCEWithLogitsLoss, optimizer AdamW + linear warmup. Theo doi Micro/Macro-F1.

## Du lieu chin
- JSON goc: nam trong [data](data) va [data/crawl](data/crawl). Kich thuoc lon; mot so file da duoc split (`topcv_full_data1.json`, ...).
- Taxonomy: `topcv_full_taxonomy.json` (luu tru ca o [crawlmore](crawlmore) va [data](data)).
- Merged snapshots: [data/mergedata](data/mergedata) va [data/datanew](data/datanew).

## Testing va kiem tra
- Sau khi gop du lieu: dem so dong va so URL duy nhat (Spark `count`, `dropDuplicates`).
- Sau khi auto-labeling: kiem tra ty le mau co nhan, Micro-F1 tren holdout nho.
- Sau khi training: bao cao Micro/Macro-F1, Hamming Loss; thu voi nguong 0.4 cho inference.

## Luu y
- Dung encoding UTF-8 khi doc/ghi JSON (`encoding="utf-8"`).
- Selenium co the bi block IP; can them delay, user-agent hoac proxies neu can.
- Khong commit du lieu nhay cam (tokens, cookies). Dat vao `.env` hoac tham so CLI.
