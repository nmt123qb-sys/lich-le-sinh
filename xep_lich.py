import json
import csv
import random
import datetime
import os
import urllib.request
from collections import Counter
 
TZ = datetime.timezone(datetime.timedelta(hours=7))
TEN_THU = ["Thứ 2", "Thứ 3", "Thứ 4", "Thứ 5", "Thứ 6", "Thứ 7", "Chủ nhật"]
MA = ["T2", "T3", "T4", "T5", "T6", "T7", "CN"]
SO_NGUOI = [2, 2, 2, 2, 2, 4, 4]
LICH_SU = "lich_su.json"
LICH_HEN = "lich_hen.json"
LICH_LUU_TRU = "lich_luu_tru.json"
URL_DOI_CA = "https://script.google.com/macros/s/AKfycbxtLjruqj8vuYRIe5JMYpzO7qfLfV7-lcwNGsNhTd-CNmb6aFZU1Pe86R3YX8Mp7Q7JtQ/exec"
 
with open("danh_sach.json", encoding="utf-8") as f:
    ds = json.load(f)
 
NHOM_A = ds["A"]
NHOM_B = ds["B"]
LUOT = ds["so_luot"]
TEN_A = {p["ten"] for p in NHOM_A}
DS = ([(p, "A") for p in NHOM_A if not p.get("tam_nghi")]
      + [(p, "B") for p in NHOM_B if not p.get("tam_nghi")])
TAT_CA_NGUOI = {p["ten"]: "A" for p in NHOM_A}
TAT_CA_NGUOI.update({p["ten"]: "B" for p in NHOM_B})
 
 
def duoc_giup(p, d):
    if p.get("tam_nghi"):
        return False
    if MA[d] in p.get("ngay_ban", []):
        return False
    dd = p.get("ngay_duoc_giup")
    return dd is None or MA[d] in dd
 
 
def gioi_han(nhom, p):
    # Nghỉ được duyệt ngày nào thì giảm số lượt tối thiểu bấy nhiêu
    return max(0, LUOT[nhom]["min"] - p.get("so_nghi", 0)), LUOT[nhom]["max"]
 
 
def doc_json(path, mac):
    if not os.path.exists(path):
        return mac
    with open(path, encoding="utf-8") as f:
        return json.load(f)
 
 
def ghi_json(path, du_lieu):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(du_lieu, f, ensure_ascii=False, indent=2)
 
 
def cap_nhat_lich_su():
    su = doc_json(LICH_SU, {})
    lich = doc_json("lich.json", None)
    if lich and lich.get("thu_hai") and lich.get("ngay") and lich["thu_hai"] not in su:
        dem = {}
        for n in lich["ngay"]:
            for t in n["A"] + n["B"]:
                dem[t] = dem.get(t, 0) + 1
        su[lich["thu_hai"]] = dem
    ghi_json(LICH_SU, su)
    return su
 
 
def luot_trong_thang(su, thu_hai):
    thang = thu_hai.isoformat()[:7]
    tong = {}
    for ngay_dau, dem in su.items():
        if ngay_dau[:7] == thang and ngay_dau < thu_hai.isoformat():
            for t, c in dem.items():
                tong[t] = tong.get(t, 0) + c
    return tong
 
 
def doc_don():
    """Đọc mọi đơn (đổi ca và xin nghỉ). Không đọc được thì dừng, để không xếp nhầm người nghỉ."""
    url = URL_DOI_CA + "?loai=doica&" + str(int(datetime.datetime.now().timestamp()))
    try:
        with urllib.request.urlopen(url, timeout=30) as r:
            return json.loads(r.read().decode("utf-8"))
    except Exception as e:
        raise SystemExit(f"Khong doc duoc danh sach don: {e}")
 
 
def la_don_nghi(x):
    return str(x.get("voi", "")).startswith("NGHỈ ")
 
 
def ap_dung_nghi(rows, thu_hai):
    """Đánh dấu bận cho những người có đơn nghỉ đã duyệt rơi vào tuần này."""
    nghi = set()
    for x in rows:
        if not la_don_nghi(x) or x.get("trang_thai") != "Đã xử lý":
            continue
        try:
            ngay = datetime.datetime.strptime(str(x["voi"])[5:].strip(), "%d/%m/%Y").date()
        except ValueError:
            continue
        d = (ngay - thu_hai).days
        if 0 <= d < 7:
            nghi.add((str(x.get("nguoi", "")).strip(), d))
    for p, _ in DS:
        ds = [d for t, d in nghi if t == p["ten"]]
        p["ngay_ban"] = p.get("ngay_ban", []) + [MA[d] for d in ds]
        p["so_nghi"] = len(ds)
 
 
def doi_ca_da_duyet(rows):
    moc = datetime.datetime.now(TZ) - datetime.timedelta(days=28)
    dem = Counter()
    for x in rows:
        if la_don_nghi(x) or x.get("trang_thai") != "Đã xử lý":
            continue
        try:
            tg = datetime.datetime.fromisoformat(str(x.get("thoi_gian")).replace("Z", "+00:00"))
            if tg.tzinfo is None:
                tg = tg.replace(tzinfo=TZ)
        except Exception:
            continue
        if tg >= moc:
            dem[str(x.get("nguoi", "")).strip()] += 1
    return dem
 
 
def diem_cong_bang(su, thu_hai, doi):
    truoc = [k for k in su if k < thu_hai.isoformat()]
    luot_truoc = Counter(su[max(truoc)]) if truoc else Counter()
    ten = set(luot_truoc) | set(doi)
    return {t: luot_truoc.get(t, 0) - doi.get(t, 0) for t in ten}
 
 
def chu_nhat_truoc(thu_hai):
    """Tên những người trực Chủ nhật của tuần liền trước."""
    truoc = (thu_hai - datetime.timedelta(days=7)).isoformat()
    lich = doc_json("lich.json", {}) or {}
    if lich.get("thu_hai") != truoc:
        lich = doc_json(LICH_LUU_TRU, {}).get(truoc, {})
    ngay = lich.get("ngay") or []
    if len(ngay) != 7:
        return set()
    return set(ngay[6].get("A", []) + ngay[6].get("B", []))
 
 
def lien_ke(ten, d, lich, cn_truoc=()):
    if d == 0 and ten in cn_truoc:
        return True
    for x in (d - 1, d + 1):
        if 0 <= x < 7 and any(p["ten"] == ten for p in lich[x]):
            return True
    return False
 
 
def xep(rng, tong, cb, cn_truoc=(), so_lan=20000):
    for _ in range(so_lan):
        dem = {p["ten"]: 0 for p, _ in DS}
        lich = {d: [] for d in range(7)}
        ok = True
        for d in [5, 6, 0, 1, 2, 3, 4]:
            chon = lich[d]
            if d == 5:
                for p, _ in DS:
                    if p.get("bat_buoc_T7") and duoc_giup(p, d):
                        chon.append(p)
                        dem[p["ten"]] += 1
            while len(chon) < SO_NGUOI[d]:
                ung = [(p, g) for p, g in DS
                       if p not in chon
                       and duoc_giup(p, d)
                       and dem[p["ten"]] < gioi_han(g, p)[1]
                       and not lien_ke(p["ten"], d, lich, cn_truoc)]
                if not ung:
                    ok = False
                    break
                rng.shuffle(ung)
                ung.sort(key=lambda pg: (
                    dem[pg[0]["ten"]] >= gioi_han(pg[1], pg[0])[0],
                    dem[pg[0]["ten"]] + tong.get(pg[0]["ten"], 0) + cb.get(pg[0]["ten"], 0)))
                p = ung[0][0]
                chon.append(p)
                dem[p["ten"]] += 1
            if not ok:
                break
        if ok and all(gioi_han(g, p)[0] <= dem[p["ten"]] <= gioi_han(g, p)[1]
                      for p, g in DS):
            return lich
    return None
 
 
def kiem_tra(lich, cn_truoc=()):
    dem = {p["ten"]: 0 for p, _ in DS}
    for d in range(7):
        ten = [p["ten"] for p in lich[d]]
        if len(ten) != SO_NGUOI[d] or len(set(ten)) != len(ten):
            return False
        for p in lich[d]:
            if not duoc_giup(p, d):
                return False
            dem[p["ten"]] += 1
    if {p["ten"] for p in lich[0]} & set(cn_truoc):
        return False
    for d in range(6):
        if {p["ten"] for p in lich[d]} & {p["ten"] for p in lich[d + 1]}:
            return False
    thu7 = [p["ten"] for p in lich[5]]
    for p, _ in DS:
        if p.get("bat_buoc_T7") and duoc_giup(p, 5) and p["ten"] not in thu7:
            return False
    for p, g in DS:
        mn, mx = gioi_han(g, p)
        if not (mn <= dem[p["ten"]] <= mx):
            return False
    return True
 
 
def kiem_tra_lich_ngay(ngay_list, cn_truoc=()):
    """Kiểm tra một lịch dạng [{thu,A,B}, ...] (từ lich_hen.json) có hợp lệ không."""
    if not ngay_list or len(ngay_list) != 7:
        return False
    dem = {}
    for i, n in enumerate(ngay_list):
        ten = list(n.get("A", [])) + list(n.get("B", []))
        if len(ten) != SO_NGUOI[i] or len(set(ten)) != len(ten):
            return False
        for t in ten:
            if t not in TAT_CA_NGUOI:
                return False
            nhom_list = NHOM_A if TAT_CA_NGUOI[t] == "A" else NHOM_B
            p = next((x for x in nhom_list if x["ten"] == t), None)
            if p is None or not duoc_giup(p, i):
                return False
            dem[t] = dem.get(t, 0) + 1
    if set(ngay_list[0].get("A", []) + ngay_list[0].get("B", [])) & set(cn_truoc):
        return False
    for i in range(6):
        hom = set(ngay_list[i].get("A", []) + ngay_list[i].get("B", []))
        mai = set(ngay_list[i + 1].get("A", []) + ngay_list[i + 1].get("B", []))
        if hom & mai:
            return False
    thu7 = ngay_list[5].get("A", []) + ngay_list[5].get("B", [])
    for p, g in DS:
        if p.get("bat_buoc_T7") and duoc_giup(p, 5) and p["ten"] not in thu7:
            return False
        mn, mx = gioi_han(g, p)
        if not (mn <= dem.get(p["ten"], 0) <= mx):
            return False
    return True
 
 
def lay_lich_hen(thu_hai_iso):
    """Lấy lịch admin đã phân trước cho đúng tuần này, nếu có, rồi xóa khỏi file."""
    hen = doc_json(LICH_HEN, {})
    if thu_hai_iso not in hen:
        return None
    muc = hen.pop(thu_hai_iso)
    ghi_json(LICH_HEN, hen)
    return muc
 
 
def luu_tru_tuan(du_lieu):
    """Lưu một bản sao của tuần vừa chốt vào kho lịch sử."""
    luu = doc_json(LICH_LUU_TRU, {})
    luu[du_lieu["thu_hai"]] = {
        "tuan": du_lieu["tuan"],
        "ngay": du_lieu["ngay"],
        "cap_nhat_boi": du_lieu.get("cap_nhat_boi", "bot"),
        "cap_nhat_luc": du_lieu.get("cap_nhat_luc"),
    }
    ghi_json(LICH_LUU_TRU, luu)
 
 
def da_thu_cong(thu_hai):
    lich = doc_json("lich.json", None)
    if not lich:
        return False
    return lich.get("thu_cong") is True and lich.get("thu_hai") == thu_hai.isoformat()
 
 
def main():
    hom_nay = datetime.datetime.now(TZ).date()
    thu_hai = hom_nay - datetime.timedelta(days=hom_nay.weekday()) + datetime.timedelta(days=7)
    chu_nhat = thu_hai + datetime.timedelta(days=6)
    thu_hai_iso = thu_hai.isoformat()
 
    su = cap_nhat_lich_su()
 
    if da_thu_cong(thu_hai):
        print("Tuan nay da duoc admin phan thu cong, bo qua")
        return
 
    cu = doc_json("lich.json", {}) or {}
 
    # Ưu tiên dùng lịch admin đã phân trước cho đúng tuần này
    rows = doc_don()
    ap_dung_nghi(rows, thu_hai)
    muc_hen = lay_lich_hen(thu_hai_iso)
    cn_truoc = chu_nhat_truoc(thu_hai)
    ngay = None
    boi = "bot"
    if muc_hen and kiem_tra_lich_ngay(muc_hen.get("ngay", []), cn_truoc):
        print("Dung lich da duoc admin phan truoc cho tuan nay")
        ngay = []
        for d in range(7):
            ngay_d = thu_hai + datetime.timedelta(days=d)
            n = muc_hen["ngay"][d]
            ngay.append({
                "thu": f"{TEN_THU[d]} ({ngay_d:%d/%m})",
                "A": list(n.get("A", [])),
                "B": list(n.get("B", [])),
            })
        boi = "admin"
    elif muc_hen:
        print("Lich phan truoc khong con hop le, bo di va xep lai bang bot")
 
    if ngay is None:
        tong = luot_trong_thang(su, thu_hai)
        doi = doi_ca_da_duyet(rows)
        cb = diem_cong_bang(su, thu_hai, doi)
        print("Diem cong bang:", cb)
 
        lich = None
        for lan in range(10):
            rng = random.Random(thu_hai.toordinal() + lan)
            candidate = xep(rng, tong, cb, cn_truoc)
            if candidate is not None and kiem_tra(candidate, cn_truoc):
                lich = candidate
                break
        if lich is None:
            raise SystemExit("Khong tim duoc lich thoa dieu kien, giu nguyen lich cu")
 
        ngay = []
        for d in range(7):
            ngay_d = thu_hai + datetime.timedelta(days=d)
            ten = [p["ten"] for p in lich[d]]
            ngay.append({
                "thu": f"{TEN_THU[d]} ({ngay_d:%d/%m})",
                "A": [t for t in ten if t in TEN_A],
                "B": [t for t in ten if t not in TEN_A],
            })
 
    du_lieu = {
        "tuan": f"Tuần từ {thu_hai:%d/%m/%Y} đến {chu_nhat:%d/%m/%Y}",
        "thu_hai": thu_hai_iso,
        "thu_cong": boi == "admin",
        "cap_nhat_luc": datetime.datetime.now(TZ).isoformat(),
        "cap_nhat_boi": boi,
        "ngay": ngay,
    }
    if cu.get("luu_y"):
        du_lieu["luu_y"] = cu["luu_y"]
    if cu.get("chu_de"):
        du_lieu["chu_de"] = cu["chu_de"]
 
    ghi_json("lich.json", du_lieu)
    luu_tru_tuan(du_lieu)
 
    with open("lich.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Thứ", "Người phụ trách"])
        for n in du_lieu["ngay"]:
            w.writerow([n["thu"], ", ".join(n["A"] + n["B"])])
 
    print(du_lieu["tuan"])
 
 
if __name__ == "__main__":
    main()
 
