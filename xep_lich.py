import json
import csv
import random
import datetime
import os

TZ = datetime.timezone(datetime.timedelta(hours=7))
TEN_THU = ["Thứ 2", "Thứ 3", "Thứ 4", "Thứ 5", "Thứ 6", "Thứ 7", "Chủ nhật"]
MA = ["T2", "T3", "T4", "T5", "T6", "T7", "CN"]
SO_NGUOI = [2, 2, 2, 2, 2, 4, 4]  # số người mỗi ngày, từ thứ 2 đến chủ nhật

with open("danh_sach.json", encoding="utf-8") as f:
    ds = json.load(f)

NHOM_A = ds["A"]
NHOM_B = ds["B"]
LUOT = ds["so_luot"]
TEN_A = {p["ten"] for p in NHOM_A}
DS = [(p, "A") for p in NHOM_A] + [(p, "B") for p in NHOM_B]


def duoc_giup(p, d):
    dd = p.get("ngay_duoc_giup")
    return dd is None or MA[d] in dd


def gioi_han(nhom):
    return LUOT[nhom]["min"], LUOT[nhom]["max"]


def xep(rng, so_lan=20000):
    for _ in range(so_lan):
        dem = {p["ten"]: 0 for p, _ in DS}
        lich = {d: [] for d in range(7)}
        ok = True
        # Xếp thứ 7 trước để đảm bảo anh Triều có mặt
        for d in [5, 6, 0, 1, 2, 3, 4]:
            chon = []
            if d == 5:
                for p, _ in DS:
                    if p.get("bat_buoc_T7") and duoc_giup(p, d):
                        chon.append(p)
                        dem[p["ten"]] += 1
            while len(chon) < SO_NGUOI[d]:
                ung = [(p, g) for p, g in DS
                       if p not in chon
                       and duoc_giup(p, d)
                       and dem[p["ten"]] < gioi_han(g)[1]]
                if not ung:
                    ok = False
                    break
                rng.shuffle(ung)
                # Ưu tiên người chưa đủ lượt tối thiểu, rồi người ít lượt nhất
                ung.sort(key=lambda pg: (dem[pg[0]["ten"]] >= gioi_han(pg[1])[0],
                                         dem[pg[0]["ten"]]))
                p = ung[0][0]
                chon.append(p)
                dem[p["ten"]] += 1
            if not ok:
                break
            lich[d] = chon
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
    for p, _ in DS:
        if p.get("bat_buoc_T7") and p["ten"] not in [q["ten"] for q in lich[5]]:
            return False
    for p, g in DS:
        mn, mx = gioi_han(g)
        if not (mn <= dem[p["ten"]] <= mx):
            return False
    return True


def da_thu_cong(thu_hai):
    if not os.path.exists("lich.json"):
        return False
    with open("lich.json", encoding="utf-8") as f:
        cu = json.load(f)
    return cu.get("thu_cong") is True and cu.get("thu_hai") == thu_hai.isoformat()


def main():
    hom_nay = datetime.datetime.now(TZ).date()
    # Chạy vào Chủ nhật, lấy thứ 2 của tuần kế tiếp
    thu_hai = hom_nay - datetime.timedelta(days=hom_nay.weekday()) + datetime.timedelta(days=7)
    chu_nhat = thu_hai + datetime.timedelta(days=6)

    if da_thu_cong(thu_hai):
        print("Tuan nay da duoc admin phan thu cong, bo qua")
        return

    # Thử nhiều hạt giống cho đến khi có lịch hợp lệ
    lich = None
    for lan in range(10):
        rng = random.Random(thu_hai.toordinal() + lan)
        candidate = xep(rng)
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
