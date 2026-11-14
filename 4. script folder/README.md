# เครื่องมือใน script folder

## doc_tools.py
ต้องใช้ Python 3.10 ขึ้นไป ไม่ต้องติดตั้งแพ็กเกจเพิ่ม รันจากโฟลเดอร์โครงการ

| คำสั่ง | ทำอะไร | ไฟล์ผลลัพธ์ที่ใช้ประจำ |
| --- | --- | --- |
| `structure` | ตรวจเลขบทและหัวข้อย่อยต่อเนื่อง, สารบัญตรงกับเนื้อหา, การอ้าง "บทที่ N.M" ชี้ไปหัวข้อที่มีจริง, จำนวน "N ประการ/ข้อ" ในหัวบทตรงกับย่อหน้าเปิดบท, ตัวหนา Markdown ที่เสีย ("****" หรือ `**` ไม่ครบคู่) | `1. memory folder/reports/structure_vN.md` |
| `spelling` | ตรวจตามกฎใน `3. asset folder/style_rules.json` ไม่แตะ URL, inline code และข้อความที่กฎระบุใน `exceptions` ใส่ `--apply` เพื่อแก้จริงเฉพาะกฎที่ `auto: true` ก่อนแทนคำทั้งเล่ม ให้ค้นประโยคที่พูดถึงตัวคำนั้นเอง (เช่น ข้อสังเกตเรื่องตัวสะกด) แล้วใส่ไว้ใน `exceptions` | `1. memory folder/reports/spelling_vN.md` |
| `links` | ทำบัญชีลิงก์อ้างอิงทั้งหมด พร้อมระดับ A/B/C | `2. reference folder/link_inventory.md` |
| `years` | ทำดัชนี "ชื่อผลงาน (ปี)" และแจ้งผลงานเดียวกันที่ระบุปีไม่ตรงกัน | `1. memory folder/reports/years_vN.md` |
| `diff` | เทียบ snapshot กับฉบับปัจจุบัน ใช้ทำคอลัมน์ "เดิม vs ใหม่" ใน CHANGELOG | `1. memory folder/reports/diff_roundNN.md` |
| `coverage` | เทียบหัวข้อใน Roadmap กับเนื้อหา (ก่อน "## แหล่งอ้างอิง") ตามคำสำคัญใน `3. asset folder/roadmap_coverage.json` แสดงสถานะ มีแล้ว/บางส่วน/ยังไม่มี และบทที่พบ เป็นตัวกรองเบื้องต้น ต้องอ่านบทที่ระบุซ้ำ (คำสั้นหรือคำทั่วไปทำให้เกิดผลบวกลวง) | `1. memory folder/reports/coverage_roadmap_vN.md` |

```bash
python -I "4. script folder/doc_tools.py" structure --out "1. memory folder/reports/structure_v1.md"
```

```bash
python -I "4. script folder/doc_tools.py" diff --old "1. memory folder/snapshots/v0_original_2026-11-09.md" --out "1. memory folder/reports/diff_round01.md"
```

## ขั้นตอนมาตรฐานต่อหนึ่งรอบตรวจ
1. คัดลอกฉบับปัจจุบันไป `1. memory folder/snapshots/vN_<วันที่>.md`
2. รัน `structure`, `spelling`, `years` เก็บผลเป็น vN
3. ตรวจเนื้อหาตาม [fact_check_prompt.md](fact_check_prompt.md) แล้วแก้
4. รันทั้งสามคำสั่งซ้ำ และรัน `diff` เทียบ snapshot
5. บันทึก CHANGELOG และเพิ่มแหล่งใน references_master

## ข้อจำกัดที่รู้แล้ว
- `years` จับเฉพาะรูปแบบ `*ชื่อเรื่อง* (… ปี)` ผลงานที่ไม่ได้ใส่ตัวเอียงจะไม่ถูกนับ
- `structure` ตรวจจำนวนเฉพาะคำลักษณนาม "ประการ" และ "ข้อ" ในย่อหน้าเปิดบท
- ระดับ A/B/C ใน `links` ดูจากโดเมนเท่านั้น ต้องให้คนตรวจซ้ำ
