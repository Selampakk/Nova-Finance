import calendar
import hashlib
import json
import os
import re
import sqlite3
from datetime import date, datetime, timedelta
from typing import Dict, List, Optional, Tuple

import pandas as pd

CONFIG_PATH = "config.json"
DB_PATH = "butce_veritabani.db"
DB_SCHEMA_VERSION = 3

DEFAULT_CONFIG = {
    "donem_tetikleyici": {
        "donem_modu": "pencereli_gelir",  # pencereli_gelir | sabit_takvim
        "min_aylik_tutar": 10000.0,
        "birlestirme_pencere_gun": 5,
        "gonderici_filtreleri": ["Örnek Gönderici"],
        "gonderici_filtresi_aktif": False,
        "varsayilan_hedef_gun": 24,
        "devreden_bakiye_hedefe_dahil": False,
    },
    "kendi_isimlerim": ["Adınız Soyadınız"],
    "yatirim_anahtar_kelimeleri": [
        "AK YATIRIM",
        "ESNEK BİRİKİM",
        "ESNEK BIRIKIM",
        "MİDAS",
        "MIDAS",
        "YATIRIM",
        "FON ALIM",
        "FON SATIM",
        "FON SATIŞ",
        "HİSSE",
        "MENKUL",
        "BORSA",
        "HALKA ARZ",
        "TEMETTÜ",
        "YAT. HES",
        "BES ",
    ],
    "kredi_karti_anahtar_kelimeleri": [
        "KREDİ KARTI",
        "KREDI KARTI",
        "KK BORÇ",
        "KK BORC",
        "KART BORÇ",
        "KART BORC",
    ],
    "kategori_kurallari": {
        "Market": [
            "MJET", "MİGROS", "MIGROS", "ATAKLAR", "BİM", "BIM",
            "A101", "ŞOK", "SOK", "KARADENIZ", "KARADENİZ", "MARKET",
        ],
        "Yeme-İçme & Kafe": [
            "SAMDAN", "ŞAMDAN", "AS HAN", "MCDONALDS", "HARVELS",
            "ANGEL CAFE", "SIMIT", "SİMİT", "RADYOPUB", "COFFEE",
            "CAFE", "YEMEK", "PİZZA", "PIZZA", "DOMINO", "YEMEKSEPET",
        ],
        "Alışveriş & Kişisel": [
            "N11", "TRENDYOL", "HEPSIBURADA", "AMAZON", "GRATIS",
            "GRATİS", "KOÇTAŞ", "KOCTAS", "CAVUSOGLU", "LCW", "DEFACTO",
        ],
        "Yakıt & Ulaşım": [
            "AYTEMIZ", "AYTEMİZ", "OPET", "SHELL", "PETROL",
            "BP ", "OBİLET", "OBILET", "İETT", "KENTKART", "OTOBÜS",
        ],
        "Nakit Çekim": ["PARA ÇEKME", "PARA CEKME", "ATM"],
        "Finans & Hizmet": ["FINDEKS", "FİNDEKS", "KOMİSYON", "VERGİ", "BSMV"],
    },
    "bankalar": [
        "Akbank",
        "Ziraat Bankası",
        "Yapı Kredi",
        "Garanti BBVA",
        "İş Bankası",
        "Denizbank",
        "Enpara / QNB",
        "Diğer",
    ],
    "hedef_kumbara": {
        "ad": "Acil Durum / Hedef Fonu",
        "hedef_tutar": 25000.0,
        "baslangic_birikim": 0.0,
        "kaynak": "tum_yatirimlar",
    },
}

EXTRA_INV_KEYWORDS = [
    "FON SATIM",
    "FON SATIŞ",
    "MENKUL",
    "BORSA",
    "HALKA ARZ",
    "TEMETTÜ",
    "YAT. HES",
]

BANK_TRANSFER_REGEX = re.compile(
    r"\s-\s*(Akbank|Denizbank|Garanti|T\.?c\.?\s*Ziraat|Ziraat|Yapı\s*Ve\s*Kredi|"
    r"Yapı\s*Kredi|İş\s*Bankası|Vakıfbank|QNB|Enpara|Halkbank|TEB|ING|Kuveyt|"
    r"Fibabanka|Papara|Fast|EFT|Havale|Cane)",
    re.IGNORECASE,
)

MERCHANT_PREFIX_REGEX = re.compile(
    r"^(POS\s+ALIŞVERİŞİ|POS\s+ALISVERISI|POS\s+HARCAMASI|POS\s+İŞLEMİ|POS\s+ISLEMI|"
    r"YURTİÇİ\s+POS|YURTICI\s+POS|SANAL\s+POS|BANKA\s+KARTI\s+HARCAMASI|"
    r"KART\s+HARCAMASI|TEMASSIZ\s+İŞLEM|TEMASSIZ|E-TİCARET|E-TICARET|"
    r"ALIŞVERİŞ|ALISVERIS|HARCAMA|FAST|EFT|HAVALE)\s*[-:/]*\s*",
    re.IGNORECASE,
)

WEEKDAY_NAMES_TR = ["Pzt", "Sal", "Çar", "Per", "Cum", "Cmt", "Paz"]


def tr_upper(text: str) -> str:
    if not isinstance(text, str):
        return ""
    return text.translate(str.maketrans("iıüğöşç", "İIÜĞÖŞÇ")).upper()


def tr_fold(text: str) -> str:
    """Türkçe karakter farkını (İ/I, Ş/S, Ğ/G, Ü/U, Ö/O, Ç/C) kaldırarak büyük harfe çevirir."""
    up = tr_upper(text)
    return up.translate(str.maketrans("İIÜĞÖŞÇ", "IIUGOSC"))


def _norm_desc_for_key(text: str) -> str:
    up = tr_upper(str(text or ""))
    return re.sub(r"[^A-Z0-9İIÜĞÖŞÇ]+", "", up)[:24]


def normalize_merchant_name(desc: str) -> Tuple[str, str]:
    raw = str(desc or "").strip()
    if not raw:
        return ("BELIRSIZ", "Belirsiz İşlem")

    cleaned = raw
    cleaned = re.sub(r"\b\d{4,6}\*+\d{2,4}\b", " ", cleaned)
    cleaned = re.sub(r"\b\d{2}[./-]\d{2}[./-]\d{2,4}\b", " ", cleaned)
    cleaned = re.sub(r"\b\d{5,}\b", " ", cleaned)

    for _ in range(3):
        next_c = MERCHANT_PREFIX_REGEX.sub("", cleaned).strip()
        if next_c == cleaned:
            break
        cleaned = next_c

    cleaned = re.sub(r"\s+TR\s*$", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*[-/|:]+\s*$", "", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()

    if not cleaned:
        cleaned = raw

    folded = tr_fold(cleaned)
    words = [w for w in re.split(r"[\s\-/.,]+", folded) if w and not w.isdigit()]
    key_words = words[:3] if len(words) >= 3 else words
    group_key = " ".join(key_words) if key_words else folded[:20]

    display = cleaned[:36].strip()
    return (group_key, display)


def load_config(path: str = CONFIG_PATH) -> dict:
    if not os.path.exists(path):
        save_config(DEFAULT_CONFIG, path)
        return json.loads(json.dumps(DEFAULT_CONFIG))
    with open(path, "r", encoding="utf-8") as f:
        cfg = json.load(f)
    changed = False
    for k, v in DEFAULT_CONFIG.items():
        if k not in cfg:
            cfg[k] = json.loads(json.dumps(v))
            changed = True
        elif isinstance(v, dict) and isinstance(cfg[k], dict):
            for sub_k, sub_v in v.items():
                if sub_k not in cfg[k]:
                    cfg[k][sub_k] = sub_v
                    changed = True

    existing_inv_folded = {tr_fold(x) for x in cfg.get("yatirim_anahtar_kelimeleri", [])}
    for kw in EXTRA_INV_KEYWORDS:
        if tr_fold(kw) not in existing_inv_folded:
            cfg["yatirim_anahtar_kelimeleri"].append(kw)
            existing_inv_folded.add(tr_fold(kw))
            changed = True

    if changed:
        save_config(cfg, path)
    return cfg


def save_config(cfg: dict, path: str = CONFIG_PATH) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)


def parse_tr_number(val) -> float:
    if pd.isna(val):
        return 0.0
    if isinstance(val, (int, float)):
        return float(val)
    s = str(val).strip()
    s = re.sub(r"(TL|TRY|₺|\s)", "", s, flags=re.IGNORECASE)
    if not s or s in ("-", "--"):
        return 0.0

    negative = s.startswith("-")
    s = s.lstrip("+-")

    if "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "," in s:
        s = s.replace(".", "").replace(",", ".")
    elif "." in s:
        dot_count = s.count(".")
        if dot_count > 1:
            s = s.replace(".", "")
        else:
            tail = s.rsplit(".", 1)[1]
            if len(tail) == 3 and tail.isdigit():
                s = s.replace(".", "")

    try:
        result = float(s)
    except ValueError as exc:
        raise ValueError(f"Geçersiz sayı değeri: {val}") from exc
    return -result if negative else result


def parse_flexible_date(val) -> Optional[pd.Timestamp]:
    if pd.isna(val):
        return None
    if isinstance(val, (datetime, pd.Timestamp)):
        return pd.Timestamp(val)
    s = str(val).strip()
    if not s:
        return None
    for fmt in (
        "%Y-%m-%d-%H.%M.%S.%f",
        "%Y-%m-%d-%H.%M.%S",
        "%d.%m.%Y %H:%M:%S",
        "%d.%m.%Y %H:%M",
        "%d.%m.%Y",
        "%d/%m/%Y %H:%M:%S",
        "%d/%m/%Y",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d",
    ):
        try:
            return pd.to_datetime(s, format=fmt)
        except Exception:
            continue
    dt = pd.to_datetime(s, dayfirst=True, errors="coerce")
    return None if pd.isna(dt) else dt


def _read_raw_lines(filepath: str) -> List[str]:
    for enc in ("utf-8-sig", "utf-8", "cp1254", "iso-8859-9", "latin1"):
        try:
            with open(filepath, "r", encoding=enc) as f:
                return [l.rstrip("\r\n") for l in f.readlines()]
        except UnicodeDecodeError:
            continue
    raise ValueError("Dosya karakter kodlaması okunamadı.")


def _find_col(columns: List[str], candidates: List[str]) -> Optional[str]:
    norm_cols = {c: tr_fold(str(c)).strip() for c in columns}
    for cand in candidates:
        cand_u = tr_fold(cand)
        for orig, norm in norm_cols.items():
            if cand_u == norm or cand_u in norm:
                return orig
    return None


def _is_file_newest_first(records: List[dict]) -> bool:
    if len(records) < 2:
        return False
    first_dt = records[0]["_dt"]
    last_dt = records[-1]["_dt"]
    if first_dt > last_dt:
        return True
    if first_dt < last_dt:
        return False

    newest_score, oldest_score = 0, 0
    for i in range(len(records) - 1):
        b0, t0 = records[i]["bakiye"], records[i]["tutar"]
        b1, t1 = records[i + 1]["bakiye"], records[i + 1]["tutar"]
        if b0 is not None and b1 is not None:
            if abs((b1 + t0) - b0) < 0.05:
                newest_score += 1
            if abs((b0 + t1) - b1) < 0.05:
                oldest_score += 1
    return newest_score > oldest_score


def parse_bank_file(filepath: str, bank_name: str) -> pd.DataFrame:
    ext = os.path.splitext(filepath)[1].lower()

    if ext in (".xlsx", ".xls"):
        preview = pd.read_excel(filepath, header=None, nrows=40)
        header_row = 0
        for idx, row in preview.iterrows():
            joined = " ".join(tr_fold(str(x)) for x in row.values if pd.notna(x))
            if "TARIH" in joined and ("TUTAR" in joined or "BORC" in joined or "ALACAK" in joined):
                header_row = idx
                break
        raw_df = pd.read_excel(filepath, header=header_row)
    else:
        lines = _read_raw_lines(filepath)
        header_idx = None
        sep = ";"
        for i, line in enumerate(lines[:40]):
            up = tr_fold(line)
            if "TARIH" in up and ("TUTAR" in up or "BORC" in up or "ALACAK" in up or "ACIKLAMA" in up):
                header_idx = i
                sep = ";" if line.count(";") >= line.count(",") else ","
                break
        if header_idx is None:
            raise ValueError("Ekstrede geçerli tablo başlığı (Tarih / Tutar / Açıklama) bulunamadı.")

        headers = [h.strip() for h in lines[header_idx].split(sep)]
        data_rows = []
        for line in lines[header_idx + 1:]:
            if not line.strip():
                continue
            up = tr_fold(line)
            if any(stop in up for stop in ("AKBANK T.A.S", "GENEL MUDURLUK", "MERSIS NO", "ZIRAAT BANKASI A.S")):
                break
            parts = line.split(sep)
            if len(parts) < 3:
                continue
            if len(parts) < len(headers):
                parts += [""] * (len(headers) - len(parts))
            data_rows.append(parts[: len(headers)])
        raw_df = pd.DataFrame(data_rows, columns=headers)

    cols = list(raw_df.columns)
    col_tarih = _find_col(cols, ["İşlem Tarihi", "Tarih", "Valör Tarihi"])
    col_saat = _find_col(cols, ["Saat", "İşlem Saati"])
    col_tutar = _find_col(cols, ["İşlem Tutarı", "Tutar", "Miktar"])
    col_borc = _find_col(cols, ["Borç", "Çıkan"])
    col_alacak = _find_col(cols, ["Alacak", "Giren"])
    col_bakiye = _find_col(cols, ["Bakiye", "Güncel Bakiye", "Kalan Bakiye"])
    col_aciklama = _find_col(cols, ["Açıklama", "İşlem Açıklaması", "Detay"])

    if not col_tarih or (not col_tutar and not (col_borc or col_alacak)):
        raise ValueError(f"Gerekli sütunlar eşleştirilemedi. Bulunan sütunlar: {cols}")

    records = []
    for _, row in raw_df.iterrows():
        raw_date = row[col_tarih]
        if col_saat and pd.notna(row.get(col_saat)):
            saat_str = str(row[col_saat]).strip()
            if saat_str and saat_str.lower() != "nan":
                raw_date = f"{raw_date} {saat_str}"
        dt = parse_flexible_date(raw_date)
        if dt is None:
            continue

        if col_tutar:
            tutar = parse_tr_number(row[col_tutar])
        else:
            alacak = parse_tr_number(row[col_alacak]) if col_alacak else 0.0
            borc = abs(parse_tr_number(row[col_borc])) if col_borc else 0.0
            tutar = alacak - borc

        bakiye = None
        if col_bakiye and pd.notna(row.get(col_bakiye)):
            b_str = str(row[col_bakiye]).strip()
            if b_str and b_str not in ("-", "--", "nan", "None"):
                bakiye = round(parse_tr_number(row[col_bakiye]), 2)

        aciklama = str(row[col_aciklama]).strip() if col_aciklama and pd.notna(row[col_aciklama]) else ""

        records.append({
            "banka": bank_name.strip(),
            "_dt": dt,
            "tutar": round(tutar, 2),
            "bakiye": bakiye,
            "aciklama": aciklama,
        })

    if not records:
        raise ValueError("Dosyadan hiç geçerli işlem satırı okunamadı.")

    if _is_file_newest_first(records):
        records.reverse()

    per_day_seq: Dict[date, int] = {}
    cleaned_rows = []
    for r in records:
        dt = r["_dt"]
        if dt.hour == 0 and dt.minute == 0 and dt.second == 0 and dt.microsecond == 0:
            d = dt.date()
            seq = per_day_seq.get(d, 0)
            per_day_seq[d] = seq + 1
            dt = dt + pd.Timedelta(seconds=seq)
        cleaned_rows.append({
            "banka": r["banka"],
            "tarih_iso": dt.isoformat(),
            "tutar": r["tutar"],
            "bakiye": r["bakiye"],
            "aciklama": r["aciklama"],
        })

    return pd.DataFrame(cleaned_rows)


class BudgetDatabase:
    def __init__(self, db_path: str = DB_PATH):
        self.db_path = db_path
        self.last_auto_cleaned = 0
        self._init_db()

    def _connect(self):
        conn = sqlite3.connect(self.db_path)
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def _init_db(self):
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS islemler (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    kayit_hash TEXT UNIQUE NOT NULL,
                    banka TEXT NOT NULL,
                    tarih_iso TEXT NOT NULL,
                    tutar REAL NOT NULL,
                    bakiye REAL,
                    aciklama TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS uyelikler (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ad TEXT NOT NULL,
                    tutar REAL NOT NULL,
                    odeme_gunu INTEGER NOT NULL DEFAULT 1,
                    notlar TEXT NOT NULL DEFAULT ''
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS uyelik_odemeleri (
                    uyelik_id INTEGER NOT NULL,
                    donem_key TEXT NOT NULL,
                    odendi INTEGER NOT NULL DEFAULT 0,
                    PRIMARY KEY (uyelik_id, donem_key),
                    FOREIGN KEY (uyelik_id) REFERENCES uyelikler(id) ON DELETE CASCADE
                )
                """
            )

            def ensure_column(table: str, column: str, definition: str) -> None:
                cols = {row[1] for row in conn.execute(f"PRAGMA table_info({table})")}
                if column not in cols:
                    conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")

            ensure_column("uyelikler", "eslestirme_kelimeleri", "TEXT DEFAULT ''")
            ensure_column("uyelikler", "son_eslesen_tutar", "REAL")
            ensure_column("uyelik_odemeleri", "otomatik_eslesti", "INTEGER DEFAULT 0")
            ensure_column("uyelik_odemeleri", "manuel_degistirildi", "INTEGER DEFAULT 0")

            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS taksitler (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ad TEXT NOT NULL,
                    toplam_tutar REAL NOT NULL,
                    taksit_tutari REAL NOT NULL,
                    toplam_taksit INTEGER NOT NULL,
                    baslangic_taksit_no INTEGER NOT NULL DEFAULT 1,
                    odeme_gunu INTEGER NOT NULL DEFAULT 1,
                    kart_not TEXT NOT NULL DEFAULT '',
                    aktif INTEGER NOT NULL DEFAULT 1
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS taksit_odemeleri (
                    taksit_id INTEGER NOT NULL,
                    donem_key TEXT NOT NULL,
                    odendi INTEGER NOT NULL DEFAULT 0,
                    PRIMARY KEY (taksit_id, donem_key),
                    FOREIGN KEY (taksit_id) REFERENCES taksitler(id) ON DELETE CASCADE
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS islem_duzenlemeleri (
                    islem_id INTEGER PRIMARY KEY,
                    ozel_tur TEXT,
                    ozel_kategori TEXT,
                    ozel_aciklama TEXT,
                    haric_tut INTEGER NOT NULL DEFAULT 0,
                    FOREIGN KEY (islem_id) REFERENCES islemler(id) ON DELETE CASCADE
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS islem_bolmeleri (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    parent_islem_id INTEGER NOT NULL,
                    islem_turu TEXT NOT NULL,
                    kategori TEXT NOT NULL,
                    tutar REAL NOT NULL,
                    aciklama TEXT NOT NULL,
                    FOREIGN KEY (parent_islem_id) REFERENCES islemler(id) ON DELETE CASCADE
                )
                """
            )
            conn.commit()
            ver = conn.execute("PRAGMA user_version").fetchone()[0]

        if ver < DB_SCHEMA_VERSION:
            self.last_auto_cleaned = self.deduplicate_existing()
            with self._connect() as conn:
                conn.execute(f"PRAGMA user_version = {DB_SCHEMA_VERSION}")
                conn.commit()

    @staticmethod
    def _canonical_base_key(banka: str, tarih_iso: str, tutar: float, bakiye: Optional[float], aciklama: str) -> str:
        bank_norm = tr_upper(str(banka)).strip()
        gun_str = str(tarih_iso)[:10]
        tutar_str = f"{float(tutar):.2f}"
        if bakiye is not None and not pd.isna(bakiye):
            return f"v2|{bank_norm}|{gun_str}|{tutar_str}|B:{float(bakiye):.2f}"
        return f"v2|{bank_norm}|{gun_str}|{tutar_str}|A:{_norm_desc_for_key(aciklama)}"

    @staticmethod
    def _row_quality_score(tarih_iso: str, aciklama: str) -> Tuple[int, int]:
        has_real_time = 0
        try:
            dt = pd.to_datetime(tarih_iso, format="ISO8601")
            if dt.hour != 0 or dt.minute != 0 or dt.microsecond != 0:
                has_real_time = 1
        except Exception:
            pass
        return (has_real_time, len(str(aciklama or "")))

    def deduplicate_existing(self) -> int:
        removed = 0
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT id, kayit_hash, banka, tarih_iso, tutar, bakiye, aciklama FROM islemler ORDER BY id ASC"
            ).fetchall()
            if not rows:
                return 0

            groups: Dict[str, List[tuple]] = {}
            for r in rows:
                rid, khash, banka, tarih_iso, tutar, bakiye, aciklama = r
                bkey = self._canonical_base_key(banka, tarih_iso, tutar, bakiye, aciklama)
                groups.setdefault(bkey, []).append(r)

            to_delete: List[int] = []
            to_update: List[Tuple[str, int]] = []

            for bkey, items in groups.items():
                best = max(items, key=lambda x: self._row_quality_score(x[3], x[6]))
                new_hash = hashlib.sha256(f"{bkey}|#0".encode("utf-8")).hexdigest()
                for item in items:
                    if item[0] != best[0]:
                        to_delete.append(item[0])
                if best[1] != new_hash:
                    to_update.append((new_hash, best[0]))

            if to_delete:
                conn.executemany("DELETE FROM islemler WHERE id = ?", [(rid,) for rid in to_delete])
                removed = len(to_delete)

            if to_update:
                conn.executemany(
                    "UPDATE islemler SET kayit_hash = ? WHERE id = ?",
                    [(f"tmp_{rid}", rid) for _, rid in to_update],
                )
                conn.executemany(
                    "UPDATE islemler SET kayit_hash = ? WHERE id = ?",
                    to_update,
                )
            conn.commit()
        return removed

    def insert_dataframe(self, df: pd.DataFrame) -> Tuple[int, int]:
        added, skipped = 0, 0
        if df.empty:
            return 0, 0

        work_df = df.copy()
        work_df["_dt_sort"] = pd.to_datetime(work_df["tarih_iso"], format="ISO8601")
        work_df = work_df.sort_values("_dt_sort", kind="mergesort")

        occ_counter: Dict[str, int] = {}
        with self._connect() as conn:
            for _, r in work_df.iterrows():
                bakiye_val = None if pd.isna(r["bakiye"]) else float(r["bakiye"])
                bkey = self._canonical_base_key(r["banka"], r["tarih_iso"], float(r["tutar"]), bakiye_val, r["aciklama"])
                occ = occ_counter.get(bkey, 0)
                occ_counter[bkey] = occ + 1

                h = hashlib.sha256(f"{bkey}|#{occ}".encode("utf-8")).hexdigest()
                existing = conn.execute(
                    "SELECT id, tarih_iso, aciklama FROM islemler WHERE kayit_hash = ?",
                    (h,),
                ).fetchone()

                if existing is not None:
                    old_id, old_t, old_desc = existing
                    if self._row_quality_score(r["tarih_iso"], r["aciklama"]) > self._row_quality_score(old_t, old_desc):
                        best_t = (
                            r["tarih_iso"]
                            if self._row_quality_score(r["tarih_iso"], "")[0] >= self._row_quality_score(old_t, "")[0]
                            else old_t
                        )
                        best_desc = r["aciklama"] if len(str(r["aciklama"])) > len(str(old_desc)) else old_desc
                        conn.execute(
                            "UPDATE islemler SET tarih_iso = ?, aciklama = ? WHERE id = ?",
                            (best_t, best_desc, old_id),
                        )
                    skipped += 1
                else:
                    conn.execute(
                        "INSERT INTO islemler (kayit_hash, banka, tarih_iso, tutar, bakiye, aciklama) VALUES (?, ?, ?, ?, ?, ?)",
                        (h, r["banka"], r["tarih_iso"], float(r["tutar"]), bakiye_val, r["aciklama"]),
                    )
                    added += 1
            conn.commit()
        return added, skipped

    def load_all(self, bank_filter: Optional[str] = None) -> pd.DataFrame:
        with self._connect() as conn:
            if bank_filter and bank_filter != "Tüm Bankalar":
                df = pd.read_sql_query(
                    "SELECT id, banka, tarih_iso, tutar, bakiye, aciklama FROM islemler WHERE banka = ? ORDER BY tarih_iso ASC",
                    conn,
                    params=(bank_filter,),
                )
            else:
                df = pd.read_sql_query(
                    "SELECT id, banka, tarih_iso, tutar, bakiye, aciklama FROM islemler ORDER BY tarih_iso ASC",
                    conn,
                )
        return df

    def get_banks_in_db(self) -> List[str]:
        with self._connect() as conn:
            rows = conn.execute("SELECT DISTINCT banka FROM islemler ORDER BY banka").fetchall()
        return [r[0] for r in rows]

    def delete_bank(self, bank_name: str) -> int:
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM islemler WHERE banka = ?", (bank_name,))
            conn.commit()
            return cur.rowcount

    # -------------------- AYLIK ÜYELİKLER --------------------
    def add_subscription(
        self,
        ad: str,
        tutar: float,
        odeme_gunu: int = 1,
        notlar: str = "",
        eslestirme_kelimeleri: str = "",
    ) -> int:
        odeme_gunu = min(31, max(1, int(odeme_gunu)))
        with self._connect() as conn:
            cur = conn.execute(
                "INSERT INTO uyelikler (ad, tutar, odeme_gunu, notlar, eslestirme_kelimeleri, son_eslesen_tutar) VALUES (?, ?, ?, ?, ?, ?)",
                (
                    ad.strip(),
                    round(abs(float(tutar)), 2),
                    odeme_gunu,
                    notlar.strip(),
                    eslestirme_kelimeleri.strip(),
                    round(abs(float(tutar)), 2),
                ),
            )
            conn.commit()
            return int(cur.lastrowid)

    def update_subscription(
        self,
        sub_id: int,
        ad: str,
        tutar: float,
        odeme_gunu: int = 1,
        notlar: str = "",
        eslestirme_kelimeleri: str = "",
    ) -> None:
        odeme_gunu = min(31, max(1, int(odeme_gunu)))
        with self._connect() as conn:
            conn.execute(
                "UPDATE uyelikler SET ad = ?, tutar = ?, odeme_gunu = ?, notlar = ?, eslestirme_kelimeleri = ? WHERE id = ?",
                (
                    ad.strip(),
                    round(abs(float(tutar)), 2),
                    odeme_gunu,
                    notlar.strip(),
                    eslestirme_kelimeleri.strip(),
                    int(sub_id),
                ),
            )
            conn.commit()

    def delete_subscription(self, sub_id: int) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM uyelik_odemeleri WHERE uyelik_id = ?", (int(sub_id),))
            conn.execute("DELETE FROM uyelikler WHERE id = ?", (int(sub_id),))
            conn.commit()

    def set_subscription_paid(self, sub_id: int, donem_key: str, odendi: bool) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO uyelik_odemeleri (uyelik_id, donem_key, odendi, manuel_degistirildi)
                VALUES (?, ?, ?, 1)
                ON CONFLICT(uyelik_id, donem_key) DO UPDATE
                SET odendi = excluded.odendi,
                    manuel_degistirildi = 1
                """,
                (int(sub_id), donem_key, 1 if odendi else 0),
            )
            conn.commit()

    def get_subscriptions_for_period(self, donem_key: str) -> List[dict]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT u.id, u.ad, u.tutar, u.odeme_gunu, u.notlar,
                       COALESCE(o.odendi, 0) AS odendi,
                       COALESCE(o.otomatik_eslesti, 0) AS otomatik_eslesti,
                       COALESCE(u.eslestirme_kelimeleri, '') AS eslestirme_kelimeleri,
                       COALESCE(u.son_eslesen_tutar, u.tutar) AS son_eslesen_tutar
                FROM uyelikler u
                LEFT JOIN uyelik_odemeleri o
                  ON u.id = o.uyelik_id AND o.donem_key = ?
                ORDER BY odendi ASC, u.odeme_gunu ASC, u.ad ASC
                """,
                (donem_key,),
            ).fetchall()
        return [
            {
                "id": int(r[0]),
                "ad": r[1],
                "tutar": float(r[2]),
                "odeme_gunu": int(r[3]),
                "notlar": r[4],
                "odendi": bool(r[5]),
                "otomatik_eslesti": bool(r[6]),
                "eslestirme_kelimeleri": r[7],
                "son_eslesen_tutar": float(r[8]),
            }
            for r in rows
        ]

    def add_installment(self, ad: str, toplam_tutar: float, taksit_tutari: float,
                        toplam_taksit: int, baslangic_taksit_no: int = 1,
                        odeme_gunu: int = 1, kart_not: str = "") -> int:
        toplam_tutar = max(0.0, round(abs(float(toplam_tutar)), 2))
        taksit_tutari = max(0.0, round(abs(float(taksit_tutari)), 2))
        toplam_taksit = max(1, int(toplam_taksit))
        baslangic_taksit_no = min(toplam_taksit, max(1, int(baslangic_taksit_no)))
        odeme_gunu = min(31, max(1, int(odeme_gunu)))
        if taksit_tutari <= 0:
            raise ValueError("Aylık taksit tutarı 0'dan büyük olmalı.")
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO taksitler
                (ad, toplam_tutar, taksit_tutari, toplam_taksit, baslangic_taksit_no, odeme_gunu, kart_not, aktif)
                VALUES (?, ?, ?, ?, ?, ?, ?, 1)
                """,
                (ad.strip(), toplam_tutar, taksit_tutari, toplam_taksit,
                 baslangic_taksit_no, odeme_gunu, kart_not.strip()),
            )
            conn.commit()
            return int(cur.lastrowid)

    def update_installment(self, taksit_id: int, ad: str, toplam_tutar: float,
                           taksit_tutari: float, toplam_taksit: int,
                           baslangic_taksit_no: int = 1, odeme_gunu: int = 1,
                           kart_not: str = "") -> None:
        toplam_tutar = max(0.0, round(abs(float(toplam_tutar)), 2))
        taksit_tutari = max(0.0, round(abs(float(taksit_tutari)), 2))
        toplam_taksit = max(1, int(toplam_taksit))
        baslangic_taksit_no = min(toplam_taksit, max(1, int(baslangic_taksit_no)))
        odeme_gunu = min(31, max(1, int(odeme_gunu)))
        if taksit_tutari <= 0:
            raise ValueError("Aylık taksit tutarı 0'dan büyük olmalı.")
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE taksitler SET ad=?, toplam_tutar=?, taksit_tutari=?, toplam_taksit=?,
                baslangic_taksit_no=?, odeme_gunu=?, kart_not=? WHERE id=?
                """,
                (ad.strip(), toplam_tutar, taksit_tutari, toplam_taksit,
                 baslangic_taksit_no, odeme_gunu, kart_not.strip(), int(taksit_id)),
            )
            conn.commit()

    def delete_installment(self, taksit_id: int) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM taksit_odemeleri WHERE taksit_id = ?", (int(taksit_id),))
            conn.execute("DELETE FROM taksitler WHERE id = ?", (int(taksit_id),))
            conn.commit()

    def set_installment_paid(self, taksit_id: int, donem_key: str, odendi: bool) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO taksit_odemeleri (taksit_id, donem_key, odendi)
                VALUES (?, ?, ?)
                ON CONFLICT(taksit_id, donem_key) DO UPDATE SET odendi = excluded.odendi
                """,
                (int(taksit_id), donem_key, 1 if odendi else 0),
            )
            conn.commit()

    def get_installments_for_period(self, donem_key: str) -> List[dict]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT t.id, t.ad, t.toplam_tutar, t.taksit_tutari, t.toplam_taksit,
                       t.baslangic_taksit_no, t.odeme_gunu, t.kart_not, t.aktif,
                       COALESCE(o.odendi, 0) AS odendi
                FROM taksitler t
                LEFT JOIN taksit_odemeleri o
                  ON t.id = o.taksit_id AND o.donem_key = ?
                WHERE t.aktif = 1
                ORDER BY t.odeme_gunu ASC, t.ad ASC
                """,
                (donem_key,),
            ).fetchall()
            paid_counts = {
                int(r[0]): int(r[1])
                for r in conn.execute(
                    "SELECT taksit_id, COUNT(*) FROM taksit_odemeleri WHERE odendi=1 GROUP BY taksit_id"
                ).fetchall()
            }

        items = []
        for r in rows:
            odeme_sayisi = paid_counts.get(int(r[0]), 0)
            odenen = int(r[5]) - 1 + odeme_sayisi
            odenen = min(int(r[4]), max(0, odenen))
            kalan_adet = max(0, int(r[4]) - odenen)
            kalan_borc = round(kalan_adet * float(r[3]), 2)
            items.append({
                "id": int(r[0]), "ad": r[1], "toplam_tutar": float(r[2]),
                "taksit_tutari": float(r[3]), "toplam_taksit": int(r[4]),
                "baslangic_taksit_no": int(r[5]), "odeme_gunu": int(r[6]),
                "kart_not": r[7], "aktif": bool(r[8]), "odendi": bool(r[9]),
                "odenen_adet": odenen, "kalan_adet": kalan_adet,
                "kalan_borc": kalan_borc, "bitti": kalan_adet == 0,
            })
        return items

    def set_transaction_override(self, islem_id: int, ozel_tur: Optional[str] = None,
                                 ozel_kategori: Optional[str] = None,
                                 ozel_aciklama: Optional[str] = None,
                                 haric_tut: bool = False) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO islem_duzenlemeleri
                (islem_id, ozel_tur, ozel_kategori, ozel_aciklama, haric_tut)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(islem_id) DO UPDATE SET
                ozel_tur=excluded.ozel_tur,
                ozel_kategori=excluded.ozel_kategori,
                ozel_aciklama=excluded.ozel_aciklama,
                haric_tut=excluded.haric_tut
                """,
                (int(islem_id), ozel_tur, ozel_kategori, ozel_aciklama,
                 1 if haric_tut else 0),
            )
            conn.commit()

    def clear_transaction_override(self, islem_id: int) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM islem_bolmeleri WHERE parent_islem_id = ?", (int(islem_id),))
            conn.execute("DELETE FROM islem_duzenlemeleri WHERE islem_id = ?", (int(islem_id),))
            conn.commit()

    def replace_transaction_splits(self, parent_islem_id: int, splits: List[dict]) -> None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT tutar FROM islemler WHERE id = ?", (int(parent_islem_id),)
            ).fetchone()
            if not row:
                raise ValueError("İşlem bulunamadı.")
            original = float(row[0])
            split_sum = round(sum(float(s["tutar"]) for s in splits), 2)
            if abs(split_sum - original) > 0.01:
                raise ValueError("Alt satır tutarları orijinal işlemin tutarına eşit olmalı.")
            conn.execute("DELETE FROM islem_bolmeleri WHERE parent_islem_id = ?", (int(parent_islem_id),))
            conn.executemany(
                """
                INSERT INTO islem_bolmeleri
                (parent_islem_id, islem_turu, kategori, tutar, aciklama)
                VALUES (?, ?, ?, ?, ?)
                """,
                [
                    (int(parent_islem_id), str(s["islem_turu"]), str(s["kategori"]),
                     round(float(s["tutar"]), 2), str(s.get("aciklama", "")))
                    for s in splits
                ],
            )
            conn.commit()

    def get_transaction_state(self, islem_id: int) -> dict:
        with self._connect() as conn:
            override = conn.execute(
                "SELECT ozel_tur, ozel_kategori, ozel_aciklama, haric_tut FROM islem_duzenlemeleri WHERE islem_id=?",
                (int(islem_id),),
            ).fetchone()
            splits = conn.execute(
                "SELECT id, islem_turu, kategori, tutar, aciklama FROM islem_bolmeleri WHERE parent_islem_id=? ORDER BY id",
                (int(islem_id),),
            ).fetchall()
        return {
            "override": None if override is None else {
                "ozel_tur": override[0], "ozel_kategori": override[1],
                "ozel_aciklama": override[2], "haric_tut": bool(override[3]),
            },
            "splits": [
                {"id": r[0], "islem_turu": r[1], "kategori": r[2], "tutar": float(r[3]), "aciklama": r[4]}
                for r in splits
            ],
        }


def clamp_day(year: int, month: int, day_num: int) -> date:
    last_day = calendar.monthrange(year, month)[1]
    return date(year, month, min(max(1, int(day_num)), last_day))


def next_target_date(start_d: date, target_day: int) -> date:
    year = start_d.year + (1 if start_d.month == 12 else 0)
    month = 1 if start_d.month == 12 else start_d.month + 1
    return clamp_day(year, month, target_day)


def prev_target_date(d: date, target_day: int) -> date:
    cur_anchor = clamp_day(d.year, d.month, target_day)
    if d >= cur_anchor:
        return cur_anchor
    year = d.year - (1 if d.month == 1 else 0)
    month = 12 if d.month == 1 else d.month - 1
    return clamp_day(year, month, target_day)


def classify_transactions(df: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    if df.empty:
        return df.copy()
    df = df.copy()
    df["dt"] = pd.to_datetime(df["tarih_iso"], format="ISO8601")
    df["gun"] = df["dt"].dt.date
    df = df.sort_values("dt").reset_index(drop=True)

    dt_cfg = cfg["donem_tetikleyici"]
    min_tutar = float(dt_cfg["min_aylik_tutar"])
    gonderici_aktif = bool(dt_cfg["gonderici_filtresi_aktif"])
    gondericiler = [tr_fold(g) for g in dt_cfg["gonderici_filtreleri"] if g.strip()]
    kendi_isimler = [tr_fold(k) for k in cfg.get("kendi_isimlerim", []) if k.strip()]
    yatirim_kw = [tr_fold(k) for k in cfg.get("yatirim_anahtar_kelimeleri", []) if k.strip()]
    kk_kw = [tr_fold(k) for k in cfg.get("kredi_karti_anahtar_kelimeleri", []) if k.strip()]
    kat_kurallari = {
        k: [tr_fold(w) for w in v if w.strip()]
        for k, v in cfg.get("kategori_kurallari", {}).items()
    }

    turler, kategoriler, kisiler = [], [], []

    for _, row in df.iterrows():
        desc = str(row["aciklama"])
        desc_fold = tr_fold(desc)
        tutar = float(row["tutar"])

        is_own = any(name in desc_fold for name in kendi_isimler) and bool(BANK_TRANSFER_REGEX.search(desc))
        is_inv = any(kw in desc_fold for kw in yatirim_kw)
        is_kk = any(kw in desc_fold for kw in kk_kw)

        is_income = False
        if tutar >= min_tutar and not is_own and not is_inv and not is_kk:
            if not gonderici_aktif or any(g in desc_fold for g in gondericiler):
                is_income = True

        kisi = None
        m = BANK_TRANSFER_REGEX.search(desc)
        if m and not is_income and not is_own and not is_inv and not is_kk:
            kisi = desc[: m.start()].strip()

        if is_income:
            tur, kat = "ANA_GELIR", "Aylık Bütçe Girişi"
        elif is_inv:
            tur, kat = "YATIRIM", "Yatırım & Birikim"
        elif is_own:
            tur, kat = "KENDI_TRANSFER", "Hesaplarım Arası"
        elif is_kk:
            tur, kat = "KREDI_KARTI", "Kredi Kartı Ödemesi"
        elif kisi is not None:
            tur, kat = "ARKADAS", "Kişi Transferi"
        else:
            tur = "HARCAMA" if tutar < 0 else "DIGER_GELIR"
            kat = "Diğer"
            for k_name, kws in kat_kurallari.items():
                if any(w in desc_fold for w in kws):
                    kat = k_name
                    break

        turler.append(tur)
        kategoriler.append(kat)
        kisiler.append(kisi)

    df["islem_turu"] = turler
    df["kategori"] = kategoriler
    df["kisi"] = kisiler
    df["haric_tut"] = False
    df["duzenlendi"] = False
    df["bolundu"] = False
    df["parent_islem_id"] = df["id"] if "id" in df.columns else None
    return df


def apply_overrides_and_splits(df: pd.DataFrame, db: "BudgetDatabase") -> pd.DataFrame:
    if df.empty:
        return df.copy()

    expanded_rows = []
    for _, row in df.iterrows():
        islem_id = int(row["id"]) if "id" in row and pd.notna(row["id"]) else None
        base = row.to_dict()
        if islem_id is None:
            base["haric_tut"] = False
            base["duzenlendi"] = False
            base["bolundu"] = False
            base["parent_islem_id"] = None
            expanded_rows.append(base)
            continue

        state = db.get_transaction_state(islem_id)
        override = state["override"]
        splits = state["splits"]

        if override:
            if override["ozel_tur"]:
                base["islem_turu"] = override["ozel_tur"]
            if override["ozel_kategori"]:
                base["kategori"] = override["ozel_kategori"]
            if override["ozel_aciklama"]:
                base["aciklama"] = override["ozel_aciklama"]
            base["haric_tut"] = bool(override["haric_tut"])
            base["duzenlendi"] = True
        else:
            base["haric_tut"] = False
            base["duzenlendi"] = False

        base["bolundu"] = bool(splits)
        base["parent_islem_id"] = islem_id

        if not splits:
            expanded_rows.append(base)
            continue

        split_sum = round(sum(float(s["tutar"]) for s in splits), 2)
        if abs(split_sum - float(row["tutar"])) > 0.01:
            expanded_rows.append(base)
            continue

        first_balance = base.get("bakiye")
        for index, split in enumerate(splits):
            split_row = base.copy()
            split_row["islem_turu"] = split["islem_turu"]
            split_row["kategori"] = split["kategori"]
            split_row["tutar"] = round(float(split["tutar"]), 2)
            split_row["aciklama"] = split["aciklama"]
            split_row["bakiye"] = first_balance if index == 0 else None
            split_row["bolundu"] = True
            split_row["parent_islem_id"] = islem_id
            split_row["haric_tut"] = bool(base["haric_tut"])
            split_row["duzenlendi"] = True
            expanded_rows.append(split_row)

    out = pd.DataFrame(expanded_rows)
    if out.empty:
        return out
    out["dt"] = pd.to_datetime(out["tarih_iso"] if "tarih_iso" in out else out["dt"], format="ISO8601")
    out["gun"] = out["dt"].dt.date
    out = out.sort_values(["dt", "id"], kind="mergesort") if "id" in out else out.sort_values("dt", kind="mergesort")
    return out.reset_index(drop=True)


def _is_candidate_income_row(row, min_piece: float, gonderici_aktif: bool, gondericiler: List[str]) -> bool:
    if row["islem_turu"] == "ANA_GELIR":
        return True
    if row["islem_turu"] in ("KENDI_TRANSFER", "YATIRIM", "KREDI_KARTI"):
        return False
    tutar = float(row["tutar"])
    if tutar <= 0:
        return False
    desc_fold = tr_fold(str(row["aciklama"]))
    if gonderici_aktif:
        return any(g in desc_fold for g in gondericiler) and tutar >= min_piece
    return tutar >= min_piece


def detect_periods(cdf: pd.DataFrame, cfg: dict) -> List[dict]:
    if cdf.empty:
        return []

    dt_cfg = cfg["donem_tetikleyici"]
    mode = str(dt_cfg.get("donem_modu", "pencereli_gelir"))
    target_day = int(dt_cfg.get("varsayilan_hedef_gun", 24))
    min_tutar = float(dt_cfg.get("min_aylik_tutar", 10000.0))
    window_days = max(0, int(dt_cfg.get("birlestirme_pencere_gun", 5)))
    gonderici_aktif = bool(dt_cfg.get("gonderici_filtresi_aktif", False))
    gondericiler = [tr_fold(g) for g in dt_cfg.get("gonderici_filtreleri", []) if g.strip()]

    min_piece = max(1000.0, round(min_tutar * 0.25, 2))
    today = date.today()

    if mode == "sabit_takvim":
        first_d = cdf["gun"].iloc[0]
        last_d = cdf["gun"].iloc[-1]
        cur_start = prev_target_date(first_d, target_day)

        periods: List[dict] = []
        while cur_start <= last_d:
            cur_end = next_target_date(cur_start, target_day)
            mask = (cdf["gun"] >= cur_start) & (cdf["gun"] < cur_end)
            sub = cdf[mask]
            if not sub.empty:
                start_idx = int(sub.index[0])
                end_idx = int(sub.index[-1])

                inc_indices = [
                    idx
                    for idx, row in sub.iterrows()
                    if _is_candidate_income_row(row, min_piece, gonderici_aktif, gondericiler)
                ]
                if inc_indices:
                    cdf.loc[inc_indices, "islem_turu"] = "ANA_GELIR"
                    cdf.loc[inc_indices, "kategori"] = "Aylık Bütçe Girişi"
                    income_amount = round(float(cdf.loc[inc_indices, "tutar"].sum()), 2)
                else:
                    income_amount = 0.0

                periods.append({
                    "key": f"{cur_start.strftime('%Y-%m-%d')}_{cur_end.strftime('%Y-%m-%d')}",
                    "label": f"{cur_start.strftime('%d.%m.%Y')} → {cur_end.strftime('%d.%m.%Y')} ({income_amount:,.0f} TL)",
                    "start_idx": start_idx,
                    "end_idx": end_idx,
                    "start_dt": pd.Timestamp(cur_start),
                    "end_date": cur_end,
                    "income_amount": income_amount,
                    "is_active": False,
                    "mode": "sabit_takvim",
                })
            cur_start = cur_end

        if periods:
            periods[-1]["is_active"] = today <= periods[-1]["end_date"] + timedelta(days=5)
        return periods

    candidates = []
    for idx, row in cdf.iterrows():
        if _is_candidate_income_row(row, min_piece, gonderici_aktif, gondericiler):
            candidates.append((idx, row["dt"], float(row["tutar"])))

    clusters: List[List[Tuple[int, pd.Timestamp, float]]] = []
    for cand in candidates:
        if not clusters:
            clusters.append([cand])
        else:
            anchor_date = clusters[-1][0][1].date()
            if (cand[1].date() - anchor_date).days <= window_days:
                clusters[-1].append(cand)
            else:
                clusters.append([cand])

    qualifying_clusters = [cl for cl in clusters if sum(x[2] for x in cl) >= min_tutar]

    if not qualifying_clusters:
        s_dt = cdf["dt"].iloc[0]
        e_date = next_target_date(s_dt.date(), target_day)
        return [{
            "key": f"{s_dt.strftime('%Y-%m-%d')}_{e_date.strftime('%Y-%m-%d')}",
            "label": f"{s_dt.strftime('%d.%m.%Y')} → {e_date.strftime('%d.%m.%Y')} (Tüm Veri)",
            "start_idx": 0,
            "end_idx": len(cdf) - 1,
            "start_dt": s_dt,
            "end_date": e_date,
            "income_amount": 0.0,
            "is_active": True,
            "mode": "pencereli_gelir",
        }]

    periods = []
    for i, cl in enumerate(qualifying_clusters):
        cl_indices = [x[0] for x in cl]
        cdf.loc[cl_indices, "islem_turu"] = "ANA_GELIR"
        cdf.loc[cl_indices, "kategori"] = "Aylık Bütçe Girişi"

        start_idx = int(cl[0][0])
        start_dt = cl[0][1]
        income_amount = round(sum(x[2] for x in cl), 2)

        if i + 1 < len(qualifying_clusters):
            end_idx = int(qualifying_clusters[i + 1][0][0]) - 1
            end_date = qualifying_clusters[i + 1][0][1].date()
            is_active = False
        else:
            end_idx = len(cdf) - 1
            end_date = next_target_date(start_dt.date(), target_day)
            is_active = True

        parca_note = f" [{len(cl)} parça]" if len(cl) > 1 else ""
        periods.append({
            "key": f"{start_dt.strftime('%Y-%m-%d')}_{end_date.strftime('%Y-%m-%d')}",
            "label": f"{start_dt.strftime('%d.%m.%Y')} → {end_date.strftime('%d.%m.%Y')} ({income_amount:,.0f} TL{parca_note})",
            "start_idx": start_idx,
            "end_idx": end_idx,
            "start_dt": start_dt,
            "end_date": end_date,
            "income_amount": income_amount,
            "is_active": is_active,
            "mode": "pencereli_gelir",
        })
    return periods


def summarize_subscriptions(
    subs: List[dict],
    current_balance: float,
    remaining_days: int,
    income_amount: float,
    total_cycle_days: int,
    installments: Optional[List[dict]] = None,
) -> dict:
    total_all = round(sum(s["tutar"] for s in subs), 2)
    paid_total = round(sum(s["tutar"] for s in subs if s["odendi"]), 2)
    unpaid_total = round(sum(s["tutar"] for s in subs if not s["odendi"]), 2)
    paid_count = sum(1 for s in subs if s["odendi"])
    unpaid_count = len(subs) - paid_count

    installment_list = installments or []
    installment_total = round(sum(i["taksit_tutari"] for i in installment_list), 2)
    installment_paid = round(sum(i["taksit_tutari"] for i in installment_list if i["odendi"]), 2)
    installment_unpaid = round(sum(i["taksit_tutari"] for i in installment_list if not i["odendi"]), 2)

    rem_days = max(1, int(remaining_days))
    cycle_days = max(1, int(total_cycle_days))

    balance_after_unpaid = round(current_balance - unpaid_total - installment_unpaid, 2)
    daily_limit_after_unpaid = round(balance_after_unpaid / rem_days, 2)
    fixed_limit_after_all_subs = round(
        (income_amount - total_all - installment_total) / cycle_days,
        2,
    ) if income_amount > 0 else 0.0

    return {
        "toplam_uyelik": total_all,
        "odenen_uyelik": paid_total,
        "odenmemis_uyelik": unpaid_total,
        "toplam_adet": len(subs),
        "odenen_adet": paid_count,
        "odenmemis_adet": unpaid_count,
        "uyelik_sonrasi_bakiye": balance_after_unpaid,
        "uyelik_sonrasi_gunluk_limit": daily_limit_after_unpaid,
        "uyelik_sonrasi_sabit_limit": fixed_limit_after_all_subs,
        "toplam_taksit": installment_total,
        "odenen_taksit": installment_paid,
        "odenmemis_taksit": installment_unpaid,
        "sabitler_sonrasi_bakiye": balance_after_unpaid,
        "sabitler_sonrasi_gunluk_limit": daily_limit_after_unpaid,
    }


def forecast_upcoming_commitments(db: "BudgetDatabase", months: int = 3) -> List[dict]:
    today = date.today()
    forecast = []
    with db._connect() as conn:
        active_installments = conn.execute(
            "SELECT id, ad, taksit_tutari, toplam_taksit, baslangic_taksit_no FROM taksitler WHERE aktif=1"
        ).fetchall()
        paid_counts = {
            r[0]: int(r[1])
            for r in conn.execute(
                "SELECT taksit_id, COUNT(*) FROM taksit_odemeleri WHERE odendi=1 GROUP BY taksit_id"
            ).fetchall()
        }
        all_subscriptions = conn.execute("SELECT id, tutar FROM uyelikler").fetchall()

    subscription_load = round(sum(float(r[1]) for r in all_subscriptions), 2)

    for offset in range(1, months + 1):
        year = today.year + (today.month - 1 + offset) // 12
        month = (today.month - 1 + offset) % 12 + 1
        month_label = f"{year}-{month:02d}"
        installment_load = 0.0
        for installment in active_installments:
            taksit_id, _ad, monthly, total_count, starting = installment
            paid_count = paid_counts.get(taksit_id, 0)
            paid_through_start = max(0, int(starting) - 1)
            projected_paid = paid_through_start + paid_count + (offset - 1)
            if projected_paid < int(total_count):
                installment_load += float(monthly)
        installment_load = round(installment_load, 2)
        forecast.append({
            "ay": month_label,
            "uyelik": subscription_load,
            "taksit": installment_load,
            "toplam": round(subscription_load + installment_load, 2),
        })
    return forecast


def add_category_keyword_rule(cfg: dict, kategori: str, kelime: str, path: str = CONFIG_PATH) -> bool:
    kelime = str(kelime).strip()
    if not kategori or not kelime:
        return False
    rules = cfg.setdefault("kategori_kurallari", {})
    values = rules.setdefault(kategori, [])
    if tr_fold(kelime) not in {tr_fold(v) for v in values}:
        values.append(kelime)
        save_config(cfg, path)
        return True
    return False


def auto_match_subscriptions(p_after_df: pd.DataFrame, period_key: str, db: "BudgetDatabase") -> List[dict]:
    warnings = []
    if p_after_df.empty:
        return warnings

    outgoing = p_after_df[(p_after_df["tutar"] < 0)].copy()
    subscriptions = db.get_subscriptions_for_period(period_key)

    with db._connect() as conn:
        for sub in subscriptions:
            sub_id = sub["id"]
            state = conn.execute(
                "SELECT COALESCE(manuel_degistirildi, 0) FROM uyelik_odemeleri WHERE uyelik_id=? AND donem_key=?",
                (sub_id, period_key),
            ).fetchone()
            if state and int(state[0]) == 1:
                continue

            keywords = sub["eslestirme_kelimeleri"] or sub["ad"]
            parts = [tr_fold(p.strip()) for p in str(keywords).split(",") if p.strip()] or [tr_fold(sub["ad"])]
            candidates = []
            registered = float(sub["tutar"])
            for _, row in outgoing.iterrows():
                desc_fold = tr_fold(str(row["aciklama"]))
                actual = round(abs(float(row["tutar"])), 2)
                if any(part in desc_fold for part in parts) and registered * 0.50 <= actual <= registered * 2.20:
                    candidates.append(row)

            if candidates:
                row = max(candidates, key=lambda r: abs(float(r["tutar"])))
                actual = round(abs(float(row["tutar"])), 2)
                conn.execute(
                    """
                    INSERT INTO uyelik_odemeleri
                    (uyelik_id, donem_key, odendi, otomatik_eslesti, manuel_degistirildi)
                    VALUES (?, ?, 1, 1, 0)
                    ON CONFLICT(uyelik_id, donem_key) DO UPDATE SET
                    odendi=1, otomatik_eslesti=1
                    WHERE manuel_degistirildi=0
                    """,
                    (sub_id, period_key),
                )
                conn.execute(
                    "UPDATE uyelikler SET son_eslesen_tutar=? WHERE id=?",
                    (actual, sub_id),
                )

                diff = round(actual - registered, 2)
                diff_pct = round((diff / registered) * 100, 1) if registered > 0 else 0.0
                if diff > 5.0 or diff_pct > 5.0:
                    warnings.append({
                        "uyelik_id": sub_id,
                        "ad": sub["ad"],
                        "kayitli_tutar": registered,
                        "gercek_tutar": actual,
                        "fark_tl": diff,
                        "fark_yuzde": diff_pct,
                        "islem_tarihi": str(row["dt"]),
                    })
        conn.commit()
    return warnings


def build_smart_forecast(
    cdf: pd.DataFrame,
    db: Optional["BudgetDatabase"] = None,
    horizon_days: int = 30,
    as_of: Optional[date] = None,
) -> dict:
    today = as_of or date.today()
    horizon_days = max(1, int(horizon_days))
    empty = cdf is None or cdf.empty
    if empty:
        return {
            "as_of": today, "horizon_days": horizon_days, "current_balance": None,
            "income_monthly_avg": 0.0, "spend_daily_30": 0.0,
            "spend_daily_90": 0.0, "commitments": 0.0,
            "expected_income": 0.0, "expected_spend": 0.0,
            "expected_balance": None, "conservative_balance": None,
            "optimistic_balance": None, "income_months": 0,
            "category_changes": [], "warnings": ["Tahmin için işlem verisi bulunamadı."],
        }

    work = cdf.copy()
    if "dt" not in work.columns:
        work["dt"] = pd.to_datetime(work["tarih_iso"], errors="coerce")
    else:
        work["dt"] = pd.to_datetime(work["dt"], errors="coerce")
    work = work.dropna(subset=["dt"])
    if work.empty:
        return {
            "as_of": today, "horizon_days": horizon_days, "current_balance": None,
            "income_monthly_avg": 0.0, "spend_daily_30": 0.0,
            "spend_daily_90": 0.0, "commitments": 0.0,
            "expected_income": 0.0, "expected_spend": 0.0,
            "expected_balance": None, "conservative_balance": None,
            "optimistic_balance": None, "income_months": 0,
            "category_changes": [], "warnings": ["Geçerli tarihli işlem bulunamadı."],
        }

    warnings = []
    current_balance = None
    if "bakiye" in work.columns and "banka" in work.columns:
        latest = work.dropna(subset=["bakiye"]).sort_values("dt").groupby("banka").tail(1)
        if not latest.empty:
            current_balance = round(float(latest["bakiye"].sum()), 2)
    if current_balance is None:
        warnings.append("Ekstrelerde bakiye alanı bulunamadı; tahmini toplam bakiye hesaplanamadı.")

    if "haric_tut" in work.columns:
        work = work[~work["haric_tut"].fillna(False)].copy()
    if "islem_turu" not in work.columns:
        work["islem_turu"] = "HARCAMA"
    if "tutar" not in work.columns:
        work["tutar"] = 0.0
    work["tutar"] = pd.to_numeric(work["tutar"], errors="coerce").fillna(0.0)

    income = work[(work["islem_turu"] == "ANA_GELIR") & (work["tutar"] > 0)].copy()
    income = income[income["dt"].dt.date >= today - timedelta(days=180)]
    if not income.empty:
        income["ay"] = income["dt"].dt.to_period("M")
        monthly_income = income.groupby("ay")["tutar"].sum()
        income_monthly_avg = round(float(monthly_income.mean()), 2)
        income_months = int(monthly_income.shape[0])
    else:
        income_monthly_avg, income_months = 0.0, 0
        warnings.append("Son 6 ayda sınıflandırılmış düzenli gelir bulunamadı; gelir tahmini sıfır kabul edildi.")

    spend_types = ["HARCAMA", "KREDI_KARTI"]
    spend = work[(work["islem_turu"].isin(spend_types)) & (work["tutar"] < 0)].copy()
    if db is not None and not spend.empty and "aciklama" in spend.columns:
        known_terms = []
        try:
            with db._connect() as conn:
                for name, keywords in conn.execute(
                    "SELECT ad, COALESCE(eslestirme_kelimeleri, '') FROM uyelikler"
                ).fetchall():
                    raw_terms = keywords or name
                    known_terms.extend(tr_fold(part.strip()) for part in str(raw_terms).split(",") if part.strip())
                for name, note in conn.execute("SELECT ad, kart_not FROM taksitler WHERE aktif=1").fetchall():
                    known_terms.append(tr_fold(str(name)))
                    known_terms.extend(tr_fold(part.strip()) for part in str(note or "").split(",") if part.strip())
        except sqlite3.Error:
            known_terms = []
        known_terms = [term for term in known_terms if term]
        if known_terms:
            matched_fixed = spend["aciklama"].fillna("").map(
                lambda desc: any(term in tr_fold(str(desc)) for term in known_terms)
            )
            spend = spend.loc[~matched_fixed].copy()

    spend["harcama"] = -spend["tutar"]
    start_30 = pd.Timestamp(today - timedelta(days=29))
    start_90 = pd.Timestamp(today - timedelta(days=89))
    end = pd.Timestamp(today) + pd.Timedelta(days=1) - pd.Timedelta(microseconds=1)
    last30 = spend[(spend["dt"] >= start_30) & (spend["dt"] <= end)]
    last90 = spend[(spend["dt"] >= start_90) & (spend["dt"] <= end)]
    spend_daily_30 = round(float(last30["harcama"].sum()) / 30.0, 2)
    spend_daily_90 = round(float(last90["harcama"].sum()) / 90.0, 2)

    commitments = 0.0
    if db is not None:
        try:
            upcoming = forecast_upcoming_commitments(db, 1)
            if upcoming:
                commitments = float(upcoming[0].get("toplam", 0.0))
        except Exception as exc:
            warnings.append(f"Sabit ödeme tahmini alınamadı: {exc}")

    expected_income = income_monthly_avg * horizon_days / 30.0
    expected_spend = spend_daily_30 * horizon_days
    conservative_spend = max(spend_daily_30, spend_daily_90) * horizon_days
    optimistic_spend = min(spend_daily_30, spend_daily_90) * horizon_days

    if current_balance is not None:
        expected_balance = round(current_balance + expected_income - expected_spend - commitments, 2)
        conservative_balance = round(current_balance + expected_income - conservative_spend - commitments, 2)
        optimistic_balance = round(current_balance + expected_income - optimistic_spend - commitments, 2)
    else:
        expected_balance = conservative_balance = optimistic_balance = None

    category_changes = []
    if "kategori" in spend.columns:
        prev_start = pd.Timestamp(today - timedelta(days=59))
        prev_end = pd.Timestamp(today - timedelta(days=30)) + pd.Timedelta(days=1) - pd.Timedelta(microseconds=1)
        previous = spend[(spend["dt"] >= prev_start) & (spend["dt"] <= prev_end)]
        current_totals = last30.groupby("kategori")["harcama"].sum()
        previous_totals = previous.groupby("kategori")["harcama"].sum()
        for category in set(current_totals.index).union(previous_totals.index):
            now_value = float(current_totals.get(category, 0.0))
            old_value = float(previous_totals.get(category, 0.0))
            if now_value >= 500 and now_value > old_value * 1.2:
                change_pct = ((now_value - old_value) / old_value * 100.0) if old_value > 0 else None
                category_changes.append({
                    "kategori": str(category), "current": round(now_value, 2),
                    "previous": round(old_value, 2),
                    "change_pct": round(change_pct, 1) if change_pct is not None else None,
                })
        category_changes.sort(key=lambda item: item["current"] - item["previous"], reverse=True)

    return {
        "as_of": today, "horizon_days": horizon_days,
        "current_balance": current_balance,
        "income_monthly_avg": income_monthly_avg, "income_months": income_months,
        "expected_income": round(expected_income, 2),
        "spend_daily_30": spend_daily_30, "spend_daily_90": spend_daily_90,
        "expected_spend": round(expected_spend, 2),
        "commitments": round(commitments, 2),
        "expected_balance": expected_balance,
        "conservative_balance": conservative_balance,
        "optimistic_balance": optimistic_balance,
        "category_changes": category_changes[:5], "warnings": warnings,
    }


def compute_top_merchants(spend_df: pd.DataFrame) -> pd.DataFrame:
    if spend_df.empty:
        return pd.DataFrame(columns=["isyeri", "ziyaret", "toplam", "ortalama", "kategori"])

    only_out = spend_df[(spend_df["islem_turu"] == "HARCAMA") & (spend_df["tutar"] < 0)].copy()
    if only_out.empty:
        return pd.DataFrame(columns=["isyeri", "ziyaret", "toplam", "ortalama", "kategori"])

    keys, labels = [], []
    for desc in only_out["aciklama"]:
        k, lbl = normalize_merchant_name(desc)
        keys.append(k)
        labels.append(lbl)

    only_out["_m_key"] = keys
    only_out["_m_lbl"] = labels
    only_out["_abs"] = only_out["tutar"].abs()

    rows = []
    for _, grp in only_out.groupby("_m_key"):
        best_label = grp["_m_lbl"].value_counts().index[0]
        best_cat = grp["kategori"].value_counts().index[0]
        cnt = int(len(grp))
        tot = round(float(grp["_abs"].sum()), 2)
        avg = round(tot / cnt, 2) if cnt > 0 else 0.0
        rows.append({
            "isyeri": best_label,
            "ziyaret": cnt,
            "toplam": tot,
            "ortalama": avg,
            "kategori": best_cat,
        })

    return pd.DataFrame(rows).sort_values(["toplam", "ziyaret"], ascending=[False, False]).reset_index(drop=True)


def compute_weekday_habits(daily_df: pd.DataFrame) -> Tuple[pd.DataFrame, float, float]:
    if daily_df.empty:
        empty_df = pd.DataFrame([
            {
                "gun_idx": i,
                "gun_adi": WEEKDAY_NAMES_TR[i],
                "saf_ortalama": 0.0,
                "kk_ortalama": 0.0,
                "ortalama": 0.0,
                "toplam": 0.0,
                "gun_sayisi": 0,
            }
            for i in range(7)
        ])
        return empty_df, 0.0, 0.0

    tmp = daily_df.copy()
    tmp["gun_idx"] = tmp["gun"].apply(lambda d: d.weekday())

    rows = []
    for i in range(7):
        sub = tmp[tmp["gun_idx"] == i]
        cnt = int(len(sub))
        saf_avg = round(float(sub["net_harcama"].mean()), 2) if cnt > 0 else 0.0
        kk_avg = round(float(sub["kk_payi"].mean()), 2) if cnt > 0 else 0.0
        tot = round(float(sub["toplam_harcama"].sum()), 2) if cnt > 0 else 0.0
        avg = round(float(sub["toplam_harcama"].mean()), 2) if cnt > 0 else 0.0
        rows.append({
            "gun_idx": i,
            "gun_adi": WEEKDAY_NAMES_TR[i],
            "saf_ortalama": saf_avg,
            "kk_ortalama": kk_avg,
            "ortalama": avg,
            "toplam": tot,
            "gun_sayisi": cnt,
        })

    wdf = pd.DataFrame(rows)
    weekday_rows = tmp[tmp["gun_idx"] < 5]
    weekend_rows = tmp[tmp["gun_idx"] >= 5]
    hi_ort = round(float(weekday_rows["toplam_harcama"].mean()), 2) if not weekday_rows.empty else 0.0
    hs_ort = round(float(weekend_rows["toplam_harcama"].mean()), 2) if not weekend_rows.empty else 0.0
    return wdf, hi_ort, hs_ort


def compute_goal_status(
    goal_cfg: dict,
    all_time_inv_net: float,
    period_inv_net: float,
    raw_current_balance: float,
) -> dict:
    ad = str(goal_cfg.get("ad") or "Hedef Kumbara")
    hedef_tutar = max(1.0, float(goal_cfg.get("hedef_tutar", 25000.0)))
    baslangic = max(0.0, float(goal_cfg.get("baslangic_birikim", 0.0)))
    kaynak = str(goal_cfg.get("kaynak") or "tum_yatirimlar")

    if kaynak == "donem_yatirim":
        kaynak_tutar = max(0.0, period_inv_net)
        kaynak_etiket = "Bu Dönem Net Yatırım"
    elif kaynak == "guncel_bakiye":
        kaynak_tutar = max(0.0, raw_current_balance)
        kaynak_etiket = "Güncel Banka Bakiyesi"
    elif kaynak == "donem_artan_ve_yatirim":
        kaynak_tutar = max(0.0, raw_current_balance) + max(0.0, period_inv_net)
        kaynak_etiket = "Güncel Bakiye + Dönem Net Yatırım"
    else:
        kaynak = "tum_yatirimlar"
        kaynak_tutar = max(0.0, all_time_inv_net)
        kaynak_etiket = "Tüm Dönemler Net Yatırım"

    mevcut = round(baslangic + kaynak_tutar, 2)
    kalan = round(max(0.0, hedef_tutar - mevcut), 2)
    oran = mevcut / hedef_tutar if hedef_tutar > 0 else 0.0

    tahmini_donem = None
    if kalan > 0 and period_inv_net > 0:
        tahmini_donem = round(kalan / period_inv_net, 1)

    return {
        "ad": ad,
        "hedef_tutar": round(hedef_tutar, 2),
        "baslangic_birikim": round(baslangic, 2),
        "kaynak": kaynak,
        "kaynak_etiket": kaynak_etiket,
        "mevcut": mevcut,
        "kalan": kalan,
        "oran": oran,
        "yuzde": round(oran * 100, 1),
        "tahmini_donem": tahmini_donem,
    }


def _distribute_kk_payments(kk_df: pd.DataFrame, days_list: List[date], kk_mode: str) -> Dict[date, float]:
    shares: Dict[date, float] = {d: 0.0 for d in days_list}
    if kk_mode == "haric" or kk_df.empty or not days_list:
        return shares

    start_date = days_list[0]
    days_set = set(days_list)

    for _, r in kk_df.iterrows():
        amt = -float(r["tutar"])
        if abs(amt) < 0.005:
            continue
        pay_day = r["gun"]

        if kk_mode == "hafta":
            w_start = max(start_date, pay_day - timedelta(days=6))
            targets = [d for d in days_list if w_start <= d <= pay_day]
            if not targets:
                targets = [pay_day] if pay_day in days_set else [days_list[-1]]
        elif kk_mode == "donem":
            targets = list(days_list)
        else:
            targets = [pay_day] if pay_day in days_set else [days_list[-1]]

        per_day = amt / len(targets)
        for d in targets:
            shares[d] += per_day

    return {d: round(v, 2) for d, v in shares.items()}


def analyze_period(
    cdf: pd.DataFrame,
    period: dict,
    kk_mode: str = "haric",
    include_borsa_in_balance: bool = False,
    subscriptions: Optional[List[dict]] = None,
    installments: Optional[List[dict]] = None,
    goal_cfg: Optional[dict] = None,
    include_carryover_in_fixed: bool = False,
) -> dict:
    full_upto_period = cdf.iloc[: period["end_idx"] + 1].copy()
    before_period = cdf.iloc[: period["start_idx"]].copy()
    p_df = cdf.iloc[period["start_idx"] : period["end_idx"] + 1].copy()
    p_after = p_df[
        (p_df["islem_turu"] != "ANA_GELIR")
        & (~p_df["haric_tut"] if "haric_tut" in p_df else True)
    ].copy()

    start_date = period["start_dt"].date()
    end_date = period["end_date"]
    total_cycle_days = max(1, (end_date - start_date).days)
    income_amount = float(period["income_amount"])

    devreden_bakiye = 0.0
    if not before_period.empty:
        for _, grp in before_period.groupby("banka"):
            valid = grp.dropna(subset=["bakiye"])
            if not valid.empty:
                devreden_bakiye += float(valid.iloc[-1]["bakiye"])
    devreden_bakiye = round(devreden_bakiye, 2)

    fixed_base = income_amount + (max(0.0, devreden_bakiye) if include_carryover_in_fixed else 0.0)
    fixed_daily_limit = fixed_base / total_cycle_days if fixed_base > 0 else 0.0

    latest_bank_balances: Dict[str, float] = {}
    for banka, grp in full_upto_period.groupby("banka"):
        valid = grp.dropna(subset=["bakiye"])
        if not valid.empty:
            latest_bank_balances[banka] = float(valid.iloc[-1]["bakiye"])
    raw_current_balance = sum(latest_bank_balances.values())

    base_spend_df = p_after[p_after["islem_turu"].isin(["HARCAMA", "ARKADAS", "DIGER_GELIR"])].copy()
    inv_df = p_after[p_after["islem_turu"] == "YATIRIM"].copy()
    kk_df = p_after[p_after["islem_turu"] == "KREDI_KARTI"].copy()
    friends_df = p_after[p_after["islem_turu"] == "ARKADAS"].copy()

    spend_df = (
        p_after[p_after["islem_turu"].isin(["HARCAMA", "ARKADAS", "DIGER_GELIR", "KREDI_KARTI"])].copy()
        if kk_mode != "haric"
        else base_spend_df.copy()
    )

    yatirilan_toplam = float(-inv_df[inv_df["tutar"] < 0]["tutar"].sum()) if not inv_df.empty else 0.0
    cekilen_toplam = float(inv_df[inv_df["tutar"] > 0]["tutar"].sum()) if not inv_df.empty else 0.0
    period_inv_net = round(yatirilan_toplam - cekilen_toplam, 2)

    all_inv_df = cdf[cdf["islem_turu"] == "YATIRIM"]
    all_time_inv_net = round(float(-all_inv_df["tutar"].sum()), 2) if not all_inv_df.empty else 0.0

    borsa_added = max(0.0, period_inv_net) if include_borsa_in_balance else 0.0
    total_current_balance = raw_current_balance + borsa_added

    if not friends_df.empty:
        friend_summary = (
            friends_df.groupby("kisi")
            .agg(
                islem_sayisi=("tutar", "count"),
                giden=("tutar", lambda s: abs(s[s < 0].sum())),
                gelen=("tutar", lambda s: s[s > 0].sum()),
                net=("tutar", "sum"),
            )
            .reset_index()
            .sort_values("net")
        )
    else:
        friend_summary = pd.DataFrame(columns=["kisi", "islem_sayisi", "giden", "gelen", "net"])

    today = date.today()
    last_tx_date = p_df["gun"].max() if not p_df.empty else start_date
    in_live_window = bool(period["is_active"]) and (start_date <= today <= end_date + timedelta(days=5))

    if in_live_window:
        if last_tx_date <= end_date:
            display_end = min(max(last_tx_date, today), end_date)
        else:
            display_end = last_tx_date
    else:
        display_end = last_tx_date

    days_list: List[date] = []
    cur_d = start_date
    while cur_d <= display_end:
        days_list.append(cur_d)
        cur_d += timedelta(days=1)

    daily_kk_shares = _distribute_kk_payments(kk_df, days_list, kk_mode)

    day0_incomes = p_df[(p_df["gun"] == start_date) & (p_df["islem_turu"] == "ANA_GELIR")]
    day0_income_max_dt = day0_incomes["dt"].max() if not day0_incomes.empty else None

    daily_rows = []
    for d in days_list:
        rem_days_start = max(1, (end_date - d).days)

        if d == start_date and day0_income_max_dt is not None:
            cutoff_df = full_upto_period[full_upto_period["dt"] <= day0_income_max_dt]
        else:
            cutoff_df = full_upto_period[full_upto_period["gun"] < d]

        day_start_bal = 0.0
        seen_banks = set()
        for banka, grp in cutoff_df.groupby("banka"):
            valid = grp.dropna(subset=["bakiye"])
            if not valid.empty:
                day_start_bal += float(valid.iloc[-1]["bakiye"])
                seen_banks.add(banka)

        if d == start_date:
            day0_rows = p_df[p_df["gun"] == start_date]
            for banka, grp in day0_rows.groupby("banka"):
                if banka not in seen_banks:
                    valid = grp.dropna(subset=["bakiye"])
                    if not valid.empty:
                        first_r = valid.iloc[0]
                        day_start_bal += float(first_r["bakiye"]) - float(first_r["tutar"])

        end_cutoff = full_upto_period[full_upto_period["gun"] <= d]
        day_end_bal = 0.0
        for _, grp in end_cutoff.groupby("banka"):
            valid = grp.dropna(subset=["bakiye"])
            if not valid.empty:
                day_end_bal += float(valid.iloc[-1]["bakiye"])

        if include_borsa_in_balance and not inv_df.empty:
            if d > start_date:
                inv_before = inv_df[inv_df["gun"] < d]
                if not inv_before.empty:
                    day_start_bal += max(0.0, float(-inv_before["tutar"].sum()))
            inv_upto = inv_df[inv_df["gun"] <= d]
            if not inv_upto.empty:
                day_end_bal += max(0.0, float(-inv_upto["tutar"].sum()))

        dyn_limit = day_start_bal / rem_days_start
        day_base_rows = base_spend_df[base_spend_df["gun"] == d]
        net_spend = float(-day_base_rows["tutar"].sum()) if not day_base_rows.empty else 0.0
        kk_share = float(daily_kk_shares.get(d, 0.0))
        total_day_spend = round(net_spend + kk_share, 2)

        day_kk_raw = float(-kk_df[kk_df["gun"] == d]["tutar"].sum()) if not kk_df.empty else 0.0
        day_inv = float(-inv_df[inv_df["gun"] == d]["tutar"].sum()) if not inv_df.empty else 0.0

        daily_rows.append({
            "gun": d,
            "etiket": d.strftime("%d.%m"),
            "kalan_gun_bas": rem_days_start,
            "net_harcama": round(net_spend, 2),
            "kk_payi": round(kk_share, 2),
            "toplam_harcama": total_day_spend,
            "sabit_limit": round(fixed_daily_limit, 2),
            "sabit_fark": round(fixed_daily_limit - total_day_spend, 2),
            "dinamik_limit": round(dyn_limit, 2),
            "dinamik_fark": round(dyn_limit - total_day_spend, 2),
            "kredi_karti": round(day_kk_raw, 2),
            "yatirim": round(day_inv, 2),
            "gun_sonu_bakiye": round(day_end_bal, 2),
        })

    daily_df = pd.DataFrame(daily_rows)

    if in_live_window and today <= end_date:
        remaining_days_upcoming = max(1, (end_date - today).days)
    else:
        remaining_days_upcoming = max(1, (end_date - display_end).days)

    upcoming_dynamic_limit = total_current_balance / remaining_days_upcoming

    if not daily_df.empty:
        son_satir = daily_df.iloc[-1]
        aktif_gun_tarih = son_satir["gun"]
        aktif_gun_saf = float(son_satir["net_harcama"])
        aktif_gun_kk = float(son_satir["kk_payi"])
        aktif_gun_harcama = float(son_satir["toplam_harcama"])
        aktif_gun_limit = float(son_satir["dinamik_limit"])
    else:
        aktif_gun_tarih = today
        aktif_gun_saf = 0.0
        aktif_gun_kk = 0.0
        aktif_gun_harcama = 0.0
        aktif_gun_limit = upcoming_dynamic_limit

    aktif_gun_kalan = round(aktif_gun_limit - aktif_gun_harcama, 2)
    aktif_gun_oran = (aktif_gun_harcama / aktif_gun_limit) if aktif_gun_limit > 0 else 0.0

    subs_list = subscriptions if subscriptions is not None else []
    installment_list = installments if installments is not None else []
    sub_summary = summarize_subscriptions(
        subs_list,
        current_balance=total_current_balance,
        remaining_days=remaining_days_upcoming,
        income_amount=fixed_base,
        total_cycle_days=total_cycle_days,
        installments=installment_list,
    )

    period_avg = round(float(daily_df["toplam_harcama"].mean()), 2) if not daily_df.empty else 0.0
    if not daily_df.empty:
        last_seven = daily_df.tail(7)
        recent_avg = round(float(last_seven["toplam_harcama"].mean()), 2)
    else:
        recent_avg = 0.0

    usable_net = round(sub_summary["sabitler_sonrasi_bakiye"], 2)
    end_balance_period = round(usable_net - (period_avg * remaining_days_upcoming), 2)
    end_balance_recent = round(usable_net - (recent_avg * remaining_days_upcoming), 2)

    if period_avg > 0:
        runway_days = usable_net / period_avg
        runway_days_int = max(0, int(runway_days))
        runway_date = today + timedelta(days=runway_days_int)
    else:
        runway_days = None
        runway_days_int = None
        runway_date = None

    required_cut = round(max(0.0, ((period_avg * remaining_days_upcoming) - usable_net) / remaining_days_upcoming), 2)

    projection_rows = []
    if not daily_df.empty:
        for _, row in daily_df.iterrows():
            projection_rows.append({
                "gun": row["gun"], "gerceklesen_bakiye": round(float(row["gun_sonu_bakiye"]), 2),
                "tahmini_bakiye": None,
            })

    projection_base = usable_net
    future_start = max(today, display_end)
    future_day = future_start
    if future_day <= end_date:
        step = 0
        while future_day <= end_date:
            step += 1
            projected_period = round(projection_base - (period_avg * step), 2)
            projected_recent = round(projection_base - (recent_avg * step), 2)
            projection_rows.append({
                "gun": future_day,
                "gerceklesen_bakiye": None,
                "tahmini_bakiye": projected_period,
                "tahmini_bakiye_son7": projected_recent,
            })
            future_day += timedelta(days=1)

    projection_df = pd.DataFrame(projection_rows)
    projection = {
        "donem_ortalama_hiz": period_avg,
        "son7_gun_hizi": recent_avg,
        "kullanilabilir_net_bakiye": usable_net,
        "tahmini_donem_sonu_bakiye": end_balance_period,
        "tahmini_donem_sonu_bakiye_son7": end_balance_recent,
        "dayanacak_gun": runway_days_int,
        "sifirlanma_tarihi": runway_date,
        "gereken_gunluk_kesinti": required_cut,
        "projection_df": projection_df,
    }

    if not spend_df.empty:
        cat_summary = (
            spend_df.groupby("kategori")["tutar"]
            .sum()
            .mul(-1)
            .sort_values(ascending=False)
            .reset_index()
            .rename(columns={"tutar": "toplam"})
        )
    else:
        cat_summary = pd.DataFrame(columns=["kategori", "toplam"])

    merchant_summary = compute_top_merchants(base_spend_df)
    weekday_df, hafta_ici_ort, hafta_sonu_ort = compute_weekday_habits(daily_df)
    goal_status = compute_goal_status(
        goal_cfg or DEFAULT_CONFIG["hedef_kumbara"],
        all_time_inv_net=all_time_inv_net,
        period_inv_net=period_inv_net,
        raw_current_balance=raw_current_balance,
    )

    saf_toplam_harcama = round(float(-base_spend_df["tutar"].sum()), 2) if not base_spend_df.empty else 0.0
    toplam_kk = round(float(-kk_df["tutar"].sum()), 2) if not kk_df.empty else 0.0
    genel_toplam_harcama = round(saf_toplam_harcama + (toplam_kk if kk_mode != "haric" else 0.0), 2)

    return {
        "period": period,
        "kk_mode": kk_mode,
        "p_df": p_df,
        "p_after": p_after,
        "spend_df": spend_df,
        "inv_df": inv_df,
        "kk_df": kk_df,
        "daily_df": daily_df,
        "friend_summary": friend_summary,
        "cat_summary": cat_summary,
        "merchant_summary": merchant_summary,
        "weekday_df": weekday_df,
        "weekday_stats": {
            "hafta_ici_ort": hafta_ici_ort,
            "hafta_sonu_ort": hafta_sonu_ort,
        },
        "goal_status": goal_status,
        "bank_balances": latest_bank_balances,
        "sub_summary": sub_summary,
        "projection": projection,
        "kpi": {
            "aylik_gelir": round(income_amount, 2),
            "devreden_bakiye": devreden_bakiye,
            "devreden_dahil": bool(include_carryover_in_fixed),
            "saf_net_harcama": saf_toplam_harcama,
            "toplam_net_harcama": genel_toplam_harcama,
            "gunluk_ortalama": round(float(daily_df["toplam_harcama"].mean()), 2) if not daily_df.empty else 0.0,
            "toplam_yatirim": round(period_inv_net, 2),
            "yatirilan_toplam": round(yatirilan_toplam, 2),
            "cekilen_toplam": round(cekilen_toplam, 2),
            "tum_donem_net_yatirim": round(all_time_inv_net, 2),
            "toplam_kredi_karti": toplam_kk,
            "kk_mode": kk_mode,
            "ham_banka_bakiyesi": round(raw_current_balance, 2),
            "borsa_eklenen": round(borsa_added, 2),
            "borsa_bakiyeye_dahil": bool(include_borsa_in_balance),
            "guncel_bakiye": round(total_current_balance, 2),
            "sabit_gunluk_limit": round(fixed_daily_limit, 2),
            "kalan_gun": remaining_days_upcoming,
            "yeni_dinamik_limit": round(upcoming_dynamic_limit, 2),
            "toplam_donem_gun": total_cycle_days,
            "odenmemis_uyelik": sub_summary["odenmemis_uyelik"],
            "odenmemis_taksit": sub_summary["odenmemis_taksit"],
            "toplam_taksit_yuku": sub_summary["toplam_taksit"],
            "sabitler_sonrasi_bakiye": sub_summary["sabitler_sonrasi_bakiye"],
            "sabitler_sonrasi_gunluk_limit": sub_summary["sabitler_sonrasi_gunluk_limit"],
            "uyelik_sonrasi_bakiye": sub_summary["uyelik_sonrasi_bakiye"],
            "uyelik_sonrasi_gunluk_limit": sub_summary["uyelik_sonrasi_gunluk_limit"],
            "aktif_gun_tarih": aktif_gun_tarih.strftime("%d.%m.%Y"),
            "aktif_gun_bugun_mu": aktif_gun_tarih == today,
            "aktif_gun_saf": round(aktif_gun_saf, 2),
            "aktif_gun_kk": round(aktif_gun_kk, 2),
            "aktif_gun_harcama": round(aktif_gun_harcama, 2),
            "aktif_gun_limit": round(aktif_gun_limit, 2),
            "aktif_gun_kalan": aktif_gun_kalan,
            "aktif_gun_oran": aktif_gun_oran,
        },
    }


# =============================================================================
# NOVA FINANCE — SALT OKUNUR ANALİTİK & ÖZET YARDIMCILARI (Mevcut mantığı bozmaz)
# =============================================================================

def compute_cashflow_series(analysis: Optional[dict]) -> pd.DataFrame:
    """Genel Bakış 'Gelir ve Gider Analizi' çizgi grafiği için günlük gelir, gider ve kümülatif net nakit akışı."""
    cols = ["gun", "etiket", "gelir", "gider", "net_akis", "kumulatif_gelir", "kumulatif_gider"]
    if not analysis or analysis.get("daily_df") is None or analysis["daily_df"].empty:
        return pd.DataFrame(columns=cols)

    p_df = analysis["p_df"].copy()
    if "haric_tut" in p_df.columns:
        p_df = p_df[~p_df["haric_tut"].fillna(False)]
    daily_df = analysis["daily_df"]

    income_types = {"ANA_GELIR", "DIGER_GELIR"}
    in_df = p_df[(p_df["islem_turu"].isin(income_types)) & (p_df["tutar"] > 0)]
    in_by_day = in_df.groupby("gun")["tutar"].sum().to_dict() if not in_df.empty else {}

    rows = []
    cum_in = 0.0
    cum_out = 0.0
    for _, row in daily_df.iterrows():
        d = row["gun"]
        gelir = round(float(in_by_day.get(d, 0.0)), 2)
        gider = round(max(0.0, float(row["toplam_harcama"])), 2)
        cum_in = round(cum_in + gelir, 2)
        cum_out = round(cum_out + gider, 2)
        rows.append({
            "gun": d,
            "etiket": row["etiket"],
            "gelir": gelir,
            "gider": gider,
            "net_akis": round(cum_in - cum_out, 2),
            "kumulatif_gelir": cum_in,
            "kumulatif_gider": cum_out,
        })
    return pd.DataFrame(rows)


def compute_period_comparison(
    cdf: pd.DataFrame,
    periods: List[dict],
    selected_idx: int,
    kk_mode: str = "haric",
    include_borsa_in_balance: bool = False,
    db: Optional["BudgetDatabase"] = None,
    cfg: Optional[dict] = None,
) -> Optional[dict]:
    """Bir önceki dönemle gerçek KPI kıyaslaması üretir; önceki dönem yoksa None döner."""
    if cdf is None or cdf.empty or not periods or selected_idx <= 0 or selected_idx >= len(periods):
        return None
    prev_period = periods[selected_idx - 1]
    prev_subs = db.get_subscriptions_for_period(prev_period["key"]) if db else []
    prev_inst = db.get_installments_for_period(prev_period["key"]) if db else []
    carryover = bool((cfg or DEFAULT_CONFIG)["donem_tetikleyici"].get("devreden_bakiye_hedefe_dahil", False))
    prev_analysis = analyze_period(
        cdf,
        prev_period,
        kk_mode=kk_mode,
        include_borsa_in_balance=include_borsa_in_balance,
        subscriptions=prev_subs,
        installments=prev_inst,
        goal_cfg=(cfg or DEFAULT_CONFIG).get("hedef_kumbara"),
        include_carryover_in_fixed=carryover,
    )
    pk = prev_analysis["kpi"]
    prev_net_save = round(pk["aylik_gelir"] - pk["toplam_net_harcama"], 2)
    return {
        "prev_label": prev_period["label"],
        "guncel_bakiye": pk["guncel_bakiye"],
        "aylik_gelir": pk["aylik_gelir"],
        "toplam_net_harcama": pk["toplam_net_harcama"],
        "net_tasarruf": prev_net_save,
        "toplam_yatirim": pk["toplam_yatirim"],
    }


def get_bank_account_cards(cdf: pd.DataFrame) -> List[dict]:
    """Veritabanındaki gerçek banka kayıtlarından hesap kartı özetlerini çıkarır."""
    if cdf is None or cdf.empty or "banka" not in cdf.columns:
        return []
    cards = []
    for banka, grp in cdf.groupby("banka"):
        grp_sorted = grp.sort_values("dt")
        valid_bal = grp_sorted.dropna(subset=["bakiye"])
        balance = round(float(valid_bal.iloc[-1]["bakiye"]), 2) if not valid_bal.empty else None
        last_dt = grp_sorted["dt"].max()
        first_dt = grp_sorted["dt"].min()
        inflow = round(float(grp_sorted[grp_sorted["tutar"] > 0]["tutar"].sum()), 2)
        outflow = round(float(-grp_sorted[grp_sorted["tutar"] < 0]["tutar"].sum()), 2)
        cards.append({
            "banka": str(banka),
            "bakiye": balance,
            "son_tarih": last_dt.strftime("%d.%m.%Y") if pd.notna(last_dt) else "-",
            "ilk_tarih": first_dt.strftime("%d.%m.%Y") if pd.notna(first_dt) else "-",
            "islem_sayisi": int(len(grp_sorted)),
            "toplam_giris": inflow,
            "toplam_cikis": outflow,
        })
    cards.sort(key=lambda x: (x["bakiye"] is not None, x["bakiye"] or 0.0), reverse=True)
    return cards


def get_credit_card_summary(cdf: pd.DataFrame, period: Optional[dict] = None) -> dict:
    """Sadece gerçek KREDI_KARTI işlemlerinden kredi kartı ödeme özetini üretir (sahte limit üretmez)."""
    empty = {
        "donem_toplam": 0.0,
        "tum_toplam": 0.0,
        "donem_adet": 0,
        "tum_adet": 0,
        "son_odeme_tarihi": None,
        "kartlar": [],
    }
    if cdf is None or cdf.empty:
        return empty

    work = cdf.copy()
    if "haric_tut" in work.columns:
        work = work[~work["haric_tut"].fillna(False)]
    all_kk = work[work["islem_turu"] == "KREDI_KARTI"].copy()
    if all_kk.empty:
        return empty

    if period is not None:
        p_df = cdf.iloc[period["start_idx"] : period["end_idx"] + 1]
        if "haric_tut" in p_df.columns:
            p_df = p_df[~p_df["haric_tut"].fillna(False)]
        period_kk = p_df[p_df["islem_turu"] == "KREDI_KARTI"].copy()
    else:
        period_kk = all_kk.copy()

    kartlar = []
    for banka, grp in all_kk.groupby("banka"):
        grp_s = grp.sort_values("dt")
        p_grp = period_kk[period_kk["banka"] == banka] if not period_kk.empty else pd.DataFrame()
        kartlar.append({
            "kart_adi": f"{banka} — Kredi Kartı Ödemeleri",
            "banka": str(banka),
            "donem_odeme": round(float(-p_grp["tutar"].sum()), 2) if not p_grp.empty else 0.0,
            "toplam_odeme": round(float(-grp_s["tutar"].sum()), 2),
            "islem_sayisi": int(len(grp_s)),
            "son_odeme_tarihi": grp_s["dt"].max().strftime("%d.%m.%Y"),
        })
    kartlar.sort(key=lambda x: x["donem_odeme"], reverse=True)

    return {
        "donem_toplam": round(float(-period_kk["tutar"].sum()), 2) if not period_kk.empty else 0.0,
        "tum_toplam": round(float(-all_kk["tutar"].sum()), 2),
        "donem_adet": int(len(period_kk)),
        "tum_adet": int(len(all_kk)),
        "son_odeme_tarihi": all_kk["dt"].max().strftime("%d.%m.%Y"),
        "kartlar": kartlar,
    }


def get_database_status(db: "BudgetDatabase") -> dict:
    """Sidebar alt bilgi alanı için gerçek SQLite veritabanı durumu."""
    try:
        with db._connect() as conn:
            total = conn.execute("SELECT COUNT(*) FROM islemler").fetchone()[0]
            last_iso = conn.execute("SELECT MAX(tarih_iso) FROM islemler").fetchone()[0]
            banks = conn.execute("SELECT COUNT(DISTINCT banka) FROM islemler").fetchone()[0]
        last_fmt = "-"
        if last_iso:
            dt = pd.to_datetime(last_iso, errors="coerce")
            if pd.notna(dt):
                last_fmt = dt.strftime("%d.%m.%Y")
        size_kb = round(os.path.getsize(db.db_path) / 1024.0, 1) if os.path.exists(db.db_path) else 0.0
        return {
            "connected": True,
            "path": db.db_path,
            "total_transactions": int(total),
            "last_tx_date": last_fmt,
            "bank_count": int(banks),
            "size_kb": size_kb,
        }
    except Exception:
        return {
            "connected": False,
            "path": db.db_path,
            "total_transactions": 0,
            "last_tx_date": "-",
            "bank_count": 0,
            "size_kb": 0.0,
        }


def build_forecast_timeline(
    cdf: pd.DataFrame,
    forecast: dict,
    history_days: int = 30,
) -> pd.DataFrame:
    """Akıllı Analiz ekranı için gerçekleşen bakiye (düz) + 3 senaryo gelecek tahmini (kesikli) zaman serisi."""
    cols = ["gun", "gerceklesen", "beklenen", "iyimser", "temkinli"]
    if cdf is None or cdf.empty or forecast.get("current_balance") is None:
        return pd.DataFrame(columns=cols)

    work = cdf.copy()
    if "dt" not in work.columns:
        work["dt"] = pd.to_datetime(work["tarih_iso"], errors="coerce")
    work = work.dropna(subset=["dt"])
    if work.empty:
        return pd.DataFrame(columns=cols)
    work["gun"] = work["dt"].dt.date

    as_of = forecast.get("as_of") or date.today()
    horizon = max(1, int(forecast.get("horizon_days", 30)))
    last_data_day = min(as_of, work["gun"].max())
    hist_start = max(work["gun"].min(), last_data_day - timedelta(days=history_days - 1))

    rows = []
    cur = hist_start
    while cur <= last_data_day:
        sub = work[work["gun"] <= cur]
        bal = 0.0
        has_bal = False
        for _, grp in sub.groupby("banka"):
            valid = grp.dropna(subset=["bakiye"])
            if not valid.empty:
                bal += float(valid.iloc[-1]["bakiye"])
                has_bal = True
        if has_bal:
            rows.append({
                "gun": cur,
                "gerceklesen": round(bal, 2),
                "beklenen": None,
                "iyimser": None,
                "temkinli": None,
            })
        cur += timedelta(days=1)

    cur_bal = float(forecast["current_balance"])
    if rows:
        rows[-1]["beklenen"] = cur_bal
        rows[-1]["iyimser"] = cur_bal
        rows[-1]["temkinli"] = cur_bal
        anchor_day = rows[-1]["gun"]
    else:
        anchor_day = as_of
        rows.append({
            "gun": anchor_day,
            "gerceklesen": cur_bal,
            "beklenen": cur_bal,
            "iyimser": cur_bal,
            "temkinli": cur_bal,
        })

    exp_end = float(forecast["expected_balance"])
    opt_end = float(forecast["optimistic_balance"])
    cons_end = float(forecast["conservative_balance"])

    for step in range(1, horizon + 1):
        frac = step / float(horizon)
        rows.append({
            "gun": anchor_day + timedelta(days=step),
            "gerceklesen": None,
            "beklenen": round(cur_bal + (exp_end - cur_bal) * frac, 2),
            "iyimser": round(cur_bal + (opt_end - cur_bal) * frac, 2),
            "temkinli": round(cur_bal + (cons_end - cur_bal) * frac, 2),
        })

    return pd.DataFrame(rows)


def compute_investment_timeline(cdf: pd.DataFrame) -> dict:
    """Tüm veritabanındaki gerçek YATIRIM hareketlerinden zaman içi kümülatif değer ve dağılım üretir."""
    empty = {
        "timeline": pd.DataFrame(columns=["gun", "etiket", "kumulatif_net"]),
        "by_bank": pd.DataFrame(columns=["banka", "net_tutar"]),
        "by_channel": pd.DataFrame(columns=["kanal", "net_tutar"]),
        "all_time_net": 0.0,
        "all_time_in": 0.0,
        "all_time_out": 0.0,
        "tx_count": 0,
    }
    if cdf is None or cdf.empty:
        return empty

    work = cdf.copy()
    if "haric_tut" in work.columns:
        work = work[~work["haric_tut"].fillna(False)]
    inv = work[work["islem_turu"] == "YATIRIM"].copy()
    if inv.empty:
        return empty

    inv = inv.sort_values("dt")
    inv["net_etki"] = -inv["tutar"]

    daily = inv.groupby("gun")["net_etki"].sum().reset_index().sort_values("gun")
    daily["kumulatif_net"] = daily["net_etki"].cumsum().round(2)
    daily["etiket"] = daily["gun"].apply(lambda d: d.strftime("%d.%m"))

    by_bank = (
        inv.groupby("banka")["net_etki"]
        .sum()
        .round(2)
        .sort_values(ascending=False)
        .reset_index()
        .rename(columns={"net_etki": "net_tutar"})
    )

    def _detect_channel(desc: str) -> str:
        dfold = tr_fold(str(desc))
        if "MIDAS" in dfold:
            return "Midas"
        if "AK YATIRIM" in dfold:
            return "Ak Yatırım"
        if "FON" in dfold:
            return "Yatırım Fonu"
        if "HALKA ARZ" in dfold:
            return "Halka Arz"
        if "ESNEK" in dfold or "BIRIKIM" in dfold:
            return "Esnek Birikim"
        if "BES" in dfold:
            return "BES"
        if "HISSE" in dfold or "BORSA" in dfold or "MENKUL" in dfold:
            return "Borsa / Hisse"
        return "Diğer Yatırım"

    inv["kanal"] = inv["aciklama"].map(_detect_channel)
    by_channel = (
        inv.groupby("kanal")["net_etki"]
        .sum()
        .round(2)
        .sort_values(ascending=False)
        .reset_index()
        .rename(columns={"net_etki": "net_tutar"})
    )

    all_in = round(float(inv[inv["net_etki"] > 0]["net_etki"].sum()), 2)
    all_out = round(float(-inv[inv["net_etki"] < 0]["net_etki"].sum()), 2)
    return {
        "timeline": daily[["gun", "etiket", "kumulatif_net"]],
        "by_bank": by_bank,
        "by_channel": by_channel,
        "all_time_net": round(all_in - all_out, 2),
        "all_time_in": all_in,
        "all_time_out": all_out,
        "tx_count": int(len(inv)),
    }


def compute_smart_insights(
    cdf: pd.DataFrame,
    analysis: Optional[dict],
    forecast: dict,
    db: Optional["BudgetDatabase"] = None,
) -> dict:
    """Akıllı Analiz ekranı için gerçek hesaplamalara dayalı harcama içgörüleri ve akıllı uyarılar."""
    insights = {
        "top_category": ("Veri yok", 0.0),
        "fastest_growing_category": None,
        "daily_avg_spend": 0.0,
        "savings_rate": None,
        "net_savings": 0.0,
        "smart_alerts": [],
        "reliability_note": "",
        "data_days": 0,
    }
    if cdf is None or cdf.empty:
        insights["reliability_note"] = "Yeterli veri yok: Güvenilir analiz için en az 15–30 günlük ekstre verisi önerilir."
        return insights

    span_days = max(1, (cdf["gun"].max() - cdf["gun"].min()).days + 1)
    insights["data_days"] = span_days

    if analysis:
        cat_df = analysis.get("cat_summary")
        if cat_df is not None and not cat_df.empty:
            pos_cats = cat_df[cat_df["toplam"] > 0]
            if not pos_cats.empty:
                insights["top_category"] = (str(pos_cats.iloc[0]["kategori"]), round(float(pos_cats.iloc[0]["toplam"]), 2))
        k = analysis["kpi"]
        insights["daily_avg_spend"] = float(k["gunluk_ortalama"])
        net_sav = round(float(k["aylik_gelir"]) - float(k["toplam_net_harcama"]), 2)
        insights["net_savings"] = net_sav
        if k["aylik_gelir"] > 0:
            insights["savings_rate"] = round((net_sav / float(k["aylik_gelir"])) * 100.0, 1)

    changes = forecast.get("category_changes", [])
    if changes:
        insights["fastest_growing_category"] = changes[0]
        for ch in changes[:3]:
            if ch["change_pct"] is not None:
                insights["smart_alerts"].append({
                    "level": "warning",
                    "text": f"{ch['kategori']} harcamaların önceki 30 güne göre %{ch['change_pct']:.1f} arttı ({ch['current']:,.0f} TL).",
                })
            else:
                insights["smart_alerts"].append({
                    "level": "info",
                    "text": f"{ch['kategori']} kategorisinde son 30 günde yeni harcama artışı görüldü ({ch['current']:,.0f} TL).",
                })

    if forecast.get("current_balance") is not None and forecast.get("expected_balance") is not None:
        cur_b = float(forecast["current_balance"])
        exp_b = float(forecast["expected_balance"])
        if exp_b < 0:
            insights["smart_alerts"].append({
                "level": "danger",
                "text": f"Mevcut harcama hızınla 30 gün sonunda bakiyen eksiye ({exp_b:,.0f} TL) düşebilir.",
            })
        elif exp_b < cur_b * 0.6:
            insights["smart_alerts"].append({
                "level": "warning",
                "text": f"Mevcut harcama hızınla 30 gün sonunda bakiyen belirgin şekilde azalabilir ({cur_b:,.0f} TL → {exp_b:,.0f} TL).",
            })
        else:
            insights["smart_alerts"].append({
                "level": "success",
                "text": f"Mevcut harcama hızınla 30 gün sonunda bakiyen dengeli seyrediyor (Beklenen: {exp_b:,.0f} TL).",
            })

    if analysis and analysis["kpi"]["aylik_gelir"] > 0:
        subs_load = float(analysis["sub_summary"]["toplam_uyelik"]) + float(analysis["sub_summary"]["toplam_taksit"])
        ratio = (subs_load / float(analysis["kpi"]["aylik_gelir"])) * 100.0
        if ratio >= 25.0:
            insights["smart_alerts"].append({
                "level": "warning",
                "text": f"Sabit abonelik ve taksit yükün aylık gelirinin %{ratio:.1f}'ine ulaştı ({subs_load:,.0f} TL).",
            })

    for w in forecast.get("warnings", []):
        insights["smart_alerts"].append({"level": "info", "text": w})

    if span_days < 30 or forecast.get("income_months", 0) < 2:
        insights["reliability_note"] = (
            f"Veri kapsamı: {span_days} gün, {forecast.get('income_months', 0)} gelir ayı. "
            "Veri geçmişi 60 günden kısa olduğu için uzun vadeli tahmin güvenilirliği sınırlıdır."
        )
    else:
        insights["reliability_note"] = (
            f"Veri kapsamı: {span_days} gün, {forecast.get('income_months', 0)} gelir ayı. "
            "Beklenen senaryo son 30 gün ortalamasını, iyimser/temkinli senaryolar 30 ve 90 günlük harcama hızlarını baz alır."
        )
    return insights
