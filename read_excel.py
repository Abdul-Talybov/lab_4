import os
import re
import psycopg2
import pyexcel
import pandas as pd
from db import get_conn

DATA_DIR = "spimex_excel_files"

pattern = re.compile(r"^oil_xls_(\d{4})_(\d{2})_(\d{2})\.xls$", re.IGNORECASE)


def date_from_filename(filename: str) -> str:
    y, m, d = pattern.match(filename).groups()
    return f"{y}-{m}-{d}"


def split_name(full_name: str):
    s = str(full_name).strip()
    if not s:
        return ("", None)
    product, *rest = s.split(",", 1)
    product = product.strip()
    extra = rest[0].strip() if rest and rest[0].strip() else None
    return product, extra


def clean_num(value):
    if value is None:
        return None
    s = str(value).strip()
    if s == "" or s == "-":
        return None
    s = re.sub(r"\s+", "", s)
    try:
        return float(s.replace(",", "."))
    except:
        return None


def read_excel_any(path: str) -> pd.DataFrame:
    with open(path, "rb") as f:
        sig = f.read(4)

    if sig == b"PK\x03\x04":
        return pd.read_excel(path, header=None, engine="openpyxl")

    sheet = pyexcel.get_sheet(file_name=path)
    return pd.DataFrame(sheet.to_array())


def load_to_pg(target_count: int | None = None):
    files = [file for file in os.listdir(DATA_DIR) if pattern.match(file)]
    files.sort(key=date_from_filename)

    if target_count:
        files = files[:target_count]

    if not files:
        return

    conn = get_conn()
    cur = conn.cursor()
    conn.commit()

    for file in files:
        file_date = date_from_filename(file)
        path = os.path.join(DATA_DIR, file)

        try:
            df = read_excel_any(path)
        except:
            continue

        if df.shape[1] < 15:
            continue

        code_col = df.iloc[:, 1].astype(str).str.strip()
        mask = code_col.str.match(r"^[A-Z0-9-]{8,}$", na=False)
        data = df[mask].copy()

        if data.empty:
            continue

        data = data.iloc[:, 1:15].copy()
        data.columns = [
            "КодИнструмента",
            "НаименованиеИнструмента",
            "БазисПоставки",
            "ОбъемДоговоровЕИ",
            "ОбъемДоговоровРуб",
            "ИзмРынРуб",
            "ИзмРынПроц",
            "МинЦена",
            "СреднЦена",
            "МаксЦена",
            "РынЦена",
            "ЛучшПредложение",
            "ЛучшСпрос",
            "КоличествоДоговоров",
        ]

        rows = []

        for row in data.itertuples(index=False):
            code = str(row.КодИнструмента).strip()
            name = str(row.НаименованиеИнструмента).strip()
            basis = str(row.БазисПоставки).strip()

            product, _ = split_name(name)

            volume_unit = clean_num(row.ОбъемДоговоровЕИ)
            volume_rub = clean_num(row.ОбъемДоговоровРуб)
            quantity = clean_num(row.КоличествоДоговоров)

            if not code or not product or volume_unit is None or volume_rub is None or quantity is None:
                continue

            rows.append((
                code,
                name,
                basis,
                volume_unit,
                volume_rub,
                clean_num(row.ИзмРынРуб),
                clean_num(row.ИзмРынПроц),
                clean_num(row.МинЦена),
                clean_num(row.СреднЦена),
                clean_num(row.МаксЦена),
                clean_num(row.РынЦена),
                clean_num(row.ЛучшПредложение),
                clean_num(row.ЛучшСпрос),
                int(quantity),
                file_date,
                product,
            ))

        if not rows:
            continue

        insert_sql = """
        INSERT INTO trades (
            "КодИнструмента",
            "НаименованиеИнструмента",
            "БазисПоставки",
            "ОбъемДоговоровЕИ",
            "ОбъемДоговоровРуб",
            "ИзмРынРуб",
            "ИзмРынПроц",
            "МинЦена",
            "СреднЦена",
            "МаксЦена",
            "РынЦена",
            "ЛучшПредложение",
            "ЛучшСпрос",
            "КоличествоДоговоров",
            "Дата",
            "Товар"
        )
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
        """

        cur.executemany(insert_sql, rows)
        conn.commit()

    cur.close()
    conn.close()

if __name__ == "__main__":
    load_to_pg(10)