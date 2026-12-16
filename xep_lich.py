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
URL_DOI_CA = "https://script.google.com/macros/s/AKfycbxtLjruqj8vuYRIe5JMYpzO7qfLfV7-lcwNGsNhTd-CNmb6aFZU1Pe86R3YX8Mp7Q7JtQ/exec"

with open("danh_sach.json", encoding="utf-8") as f:
    ds = json.load(f)

NHOM_A = ds["A"]
NHOM_B = ds["B"]
LUOT = ds["so_luot"]
TEN_A = {p["ten"] for p in NHOM_A}
DS = ([(p, "A") for p in NHOM_A if not p.get("tam_nghi")]
      + [(p, "B") for p in NHOM_B if not p.get("tam_nghi")])


def duoc_giup(p, d):
    if p.get("tam_nghi"):
        return False
    if MA[d] in p.get("ngay_ban", []):
        return False
    dd = p.get("ngay_duoc_giup")
    return dd is None or MA[d] in dd


def gioi_han(nhom):
    return LUOT[nhom]["min"], LUOT[nhom]["max"]


def doc_json(path, mac):
    if not os.path.exists(path):
        return mac
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def cap_nhat_lich_su():
    """Ghi số lượt của tuần đang hiển thị vào lich_su.json, nếu tuần đó chưa có."""
    su = doc_json(LICH_SU, {})
    lich = doc_json("lich.json", None)
    if lich and lich.get("thu_hai") and lich.get("ngay") and lich["thu_hai"] not in su:
        dem = {}
        for n in lich["ngay"]:
            for t in n["A"] + n["B"]:
                dem[t] = dem.get(t, 0) + 1
        su[lich["thu_hai"]] = dem
    with open(LICH_SU, "w", encoding="utf-8") as f:
        json.dump(su, f, ensure_ascii=False, indent=2)
    return su


def luot_trong_thang(su, thu_hai):
    """Tổng số lượt của mỗi người trong các tuần đã qua của cùng tháng."""
    thang = thu_hai.isoformat()[:7]
    tong = {}
    for ngay_dau, dem in su.items():
        if ngay_dau[:7] == thang and ngay_dau < thu_hai.isoformat():
            for t, c in dem.items():
                tong[t] = tong.get(t, 0) + c
    return tong


def doi_ca_da_duyet():
    """Đếm đề nghị đổi ca đã được duyệt ('Đã xử lý') của từng người trong 28 ngày gần nhất."""
    try:
        url = URL_DOI_CA + "?" + str(int(datetime.datetime.now().timestamp()))
        with urllib.request.urlopen(url, timeout=30) as r:
            rows = json.loads(r.read().decode("utf-8"))
    except Exception as e:
        print("Khong doc duoc danh sach doi ca, bo qua:", e)
        return Counter()
    moc = datetime.datetime.now(TZ) - datetime.timedelta(days=28)
    dem = Counter()
    for x in rows:
        if x.get("trang_thai") != "Đã xử lý":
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
    """Điểm = lượt tuần trước - số đổi ca đã duyệt. Điểm cao thì được xếp sau."""
    truoc = [k for k in su if k < thu_hai.isoformat()]
    luot_truoc = Counter(su[max(truoc)]) if truoc else Counter()
    ten = set(luot_truoc) | set(doi)
    return {t: luot_truoc.get(t, 0) - doi.get(t, 0) for t in ten}


def lien_ke(ten, d, lich):
    """Người này đã trực ngày liền trước hoặc liền sau chưa?"""
    for x in (d - 1, d + 1):
        if 0 <= x < 7 and any(p["ten"] == ten for p in lich[x]):
            return True
    return False


def xep(rng, tong, cb, so_lan=20000):
    for _ in range(so_lan):
        dem = {p["ten"]: 0 for p, _ in DS}
        lich = {d: [] for d in range(7)}
        ok = True
        # Xếp thứ 7 trước để đảm bảo anh Triều có mặt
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
                       and dem[p["ten"]] < gioi_han(g)[1]
                       and not lien_ke(p["ten"], d, lich)]
                if not ung:
                    ok = False
                    break
                rng.shuffle(ung)
                # Ưu tiên người chưa đủ lượt tối thiểu, rồi người ít lượt nhất,
                # có tính lượt tháng này và điểm công bằng
                ung.sort(key=lambda pg: (
                    dem[pg[0]["ten"]] >= gioi_han(pg[1])[0],
                    dem[pg[0]["ten"]] + tong.get(pg[0]["ten"], 0) + cb.get(pg[0]["ten"], 0)))
                p = ung[0][0]
                chon.append(p)
                dem[p["ten"]] += 1
            if not ok:
                break
        if ok and all(gioi_han(g)[0] <= dem[p["ten"]] <= gioi_han(g)[1]
                      for p, g in DS):
            return lich
    return None


def kiem_tra(lich):
    """Kiểm tra lại toàn bộ quy tắc trước khi ghi file."""
    dem = {p["ten"]: 0 for p, _ in DS}
    for d in range(7):
        ten = [p["ten"] for p in lich[d]]
        if len(ten) != SO_NGUOI[d] or len(set(ten)) != len(ten):
            return False
        for p in lich[d]:
            if not duoc_giup(p, d):
                return False
            dem[p["ten"]] += 1
    for d in range(6):
        if {p["ten"] for p in lich[d]} & {p["ten"] for p in lich[d + 1]}:
            return False
    thu7 = [p["ten"] for p in lich[5]]
    for p, _ in DS:
        if p.get("bat_buoc_T7") and p["ten"] not in thu7:
            return False
    for p, g in DS:
        mn, mx = gioi_han(g)
        if not (mn <= dem[p["ten"]] <= mx):
            return False
    return True


def da_thu_cong(thu_hai):
    lich = doc_json("lich.json", None)
    if not lich:
        return False
    return lich.get("thu_cong") is True and lich.get("thu_hai") == thu_hai.isoformat()


def main():
    hom_nay = datetime.datetime.now(TZ).date()
    # Chạy vào Chủ nhật, lấy thứ 2 của tuần kế tiếp
    thu_hai = hom_nay - datetime.timedelta(days=hom_nay.weekday()) + datetime.timedelta(days=7)
    chu_nhat = thu_hai + datetime.timedelta(days=6)

    su = cap_nhat_lich_su()

    if da_thu_cong(thu_hai):
        print("Tuan nay da duoc admin phan thu cong, bo qua")
        return

    tong = luot_trong_thang(su, thu_hai)
    doi = doi_ca_da_duyet()
    cb = diem_cong_bang(su, thu_hai, doi)
    print("Diem cong bang:", cb)

    lich = None
    for lan in range(10):
        rng = random.Random(thu_hai.toordinal() + lan)
        candidate = xep(rng, tong, cb)
        if candidate is not None and kiem_tra(candidate):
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
        "thu_hai": thu_hai.isoformat(),
        "thu_cong": False,
        "ngay": ngay,
    }
    luu_y = (doc_json("lich.json", {}) or {}).get("luu_y")
    if luu_y:
        du_lieu["luu_y"] = luu_y

    with open("lich.json", "w", encoding="utf-8") as f:
        json.dump(du_lieu, f, ensure_ascii=False, indent=2)

    with open("lich.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Thứ", "Người phụ trách"])
        for n in ngay:
            w.writerow([n["thu"], ", ".join(n["A"] + n["B"])])

    print(du_lieu["tuan"])


if __name__ == "__main__":
    main()
