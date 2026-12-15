import json
import csv
import random
import datetime
import os

TZ = datetime.timezone(datetime.timedelta(hours=7))
TEN_THU = ["Thứ 2", "Thứ 3", "Thứ 4", "Thứ 5", "Thứ 6", "Thứ 7", "Chủ nhật"]
MA = ["T2", "T3", "T4", "T5", "T6", "T7", "CN"]

with open("danh_sach.json", encoding="utf-8") as f:
    ds = json.load(f)

NHOM_A = ds["A"]
NHOM_B = ds["B"]
LUOT = ds["so_luot"]


def duoc_giup(nguoi, ngay):
    dd = nguoi.get("ngay_duoc_giup")
    return dd is None or MA[ngay] in dd


def xep_A(rng):
    mn, mx = LUOT["A"]["min"], LUOT["A"]["max"]
    bat_buoc = [p["ten"] for p in NHOM_A if p.get("bat_buoc_T7")]
    for _ in range(20000):
        dem = {p["ten"]: 0 for p in NHOM_A}
        lich = {d: [] for d in range(7)}
        ok = True
        for ten in bat_buoc:
            if not duoc_giup(next(p for p in NHOM_A if p["ten"] == ten), 5):
                ok = False
                break
            lich[5].append(ten)
            dem[ten] += 1
        if not ok:
            return None
        for d in [5, 0, 1, 2, 3, 4, 6]:
            can = 1 if d < 5 else 2
            while len(lich[d]) < can:
                ung = [p for p in NHOM_A
                       if duoc_giup(p, d)
                       and dem[p["ten"]] < mx
                       and p["ten"] not in lich[d]]
                if not ung:
                    ok = False
                    break
                rng.shuffle(ung)
                ung.sort(key=lambda p: dem[p["ten"]])
                chon = ung[0]["ten"]
                lich[d].append(chon)
                dem[chon] += 1
            if not ok:
                break
        if ok and all(mn <= v <= mx for v in dem.values()):
            return lich
    return None


def xep_B(rng):
    mn, mx = LUOT["B"]["min"], LUOT["B"]["max"]
    best, best_diem = None, -1
    for _ in range(3000):
        dem = {p["ten"]: 0 for p in NHOM_B}
        lich = {d: [] for d in range(7)}
        for d in range(7):
            can = 1 if d < 5 else 2
            for _ in range(can):
                ung = [p for p in NHOM_B
                       if duoc_giup(p, d)
                       and dem[p["ten"]] < mx
                       and p["ten"] not in lich[d]]
                if not ung:
                    break
                rng.shuffle(ung)
                ung.sort(key=lambda p: dem[p["ten"]])
                chon = ung[0]["ten"]
                lich[d].append(chon)
                dem[chon] += 1
        if all(mn <= v <= mx for v in dem.values()):
            diem = sum(len(v) for v in lich.values())
            if diem > best_diem:
                best, best_diem = lich, diem
            if diem >= 8:
                break
    return best


def da_thu_cong(thu_hai):
    if not os.path.exists("lich.json"):
        return False
    with open("lich.json", encoding="utf-8") as f:
        cu = json.load(f)
    return cu.get("thu_cong") is True and cu.get("thu_hai") == thu_hai.isoformat()


def main():
    hom_nay = datetime.datetime.now(TZ).date()
    thu_hai = hom_nay - datetime.timedelta(days=hom_nay.weekday())
    chu_nhat = thu_hai + datetime.timedelta(days=6)
    rng = random.Random(thu_hai.toordinal())

    if da_thu_cong(thu_hai):
        print("Tuan nay da duoc admin phan thu cong, bo qua")
        return

    lich_A = xep_A(rng)
    lich_B = xep_B(rng)
    if lich_A is None or lich_B is None:
        raise SystemExit("Khong tim duoc lich thoa dieu kien")

    ngay = []
    for d in range(7):
        ngay_d = thu_hai + datetime.timedelta(days=d)
        ngay.append({
            "thu": f"{TEN_THU[d]} ({ngay_d:%d/%m})",
            "A": lich_A[d],
            "B": lich_B[d],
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
