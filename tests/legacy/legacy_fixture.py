"""Eski loyiha sxemasidagi SINOV bazasi (haqiqiy shaxsiy ma'lumotsiz, to'qima qiymatlar).

Jadval/ustun nomlari eski migratsiyalarning (appone, apptwo) yakuniy holatiga mos.
"""

import sqlite3
from pathlib import Path

DDL = """
CREATE TABLE appone_oquvchi (id INTEGER PRIMARY KEY, ism TEXT, familiya TEXT, manzil TEXT,
    maktab TEXT, telefon TEXT, ota_onasi TEXT, ota_ona_telefon TEXT, oylik_tulov DECIMAL);
CREATE TABLE appone_fan (id INTEGER PRIMARY KEY, nomi TEXT);
CREATE TABLE appone_fan_guruh (id INTEGER PRIMARY KEY, fan_id INT, guruh_id INT);
CREATE TABLE appone_oqituvchi (id INTEGER PRIMARY KEY, ism TEXT, tel TEXT, maosh INT, foiz REAL);
CREATE TABLE appone_oqituvchi_fani (id INTEGER PRIMARY KEY, oqituvchi_id INT, fan_id INT);
CREATE TABLE appone_chiqimlar (id INTEGER PRIMARY KEY, oqituvchi_id INT, sana DATE, summa INT, oy TEXT);
CREATE TABLE apptwo_guruh (id INTEGER PRIMARY KEY, nomi TEXT, daraja TEXT, narx INT, kutish BOOL);
CREATE TABLE apptwo_guruh_oquvchi (id INTEGER PRIMARY KEY, guruh_id INT, oquvchi_id INT);
CREATE TABLE apptwo_tolov (id INTEGER PRIMARY KEY, oquvchi_id INT, summa DECIMAL, oqituvchi_id INT,
    guruh_id INT, fan_id INT, oy TEXT, sana DATETIME);
"""


def make_legacy_db(path: Path, *, tolovlar=None, chiqimlar=None, maosh=568000, fan_guruh=None,
                   guruh_oquvchi=None, daraja="Katta", foiz=40.0) -> Path:  # fmt: skip
    """Standart holat: 1 fan, 1 o'qituvchi (40 %), 1 guruh, 2 o'quvchi, 2 to'lov, 1 chiqim.

    ulush: 300000×40% + 300000×40% = 240000; chiqim 200000 → hisob 40000 (maosh=568000 bo'lsa farq 528000).
    """
    connection = sqlite3.connect(path)
    connection.executescript(DDL)
    connection.executemany(
        "INSERT INTO appone_oquvchi VALUES (?,?,?,?,?,?,?,?,?)",
        [
            (
                1,
                "Ali",
                "Valiyev",
                "Chilonzor 7-uy",
                "5-maktab",
                "+998901112233",
                "Karim",
                "+998901112244",
                300000,
            ),
            (2, "Vali", "Aliyev", "Yunusobod 3-uy", "7-maktab", "901112255 ", None, None, 250000),
        ],
    )
    connection.execute("INSERT INTO appone_fan VALUES (1, 'Matematika')")
    connection.execute(
        "INSERT INTO appone_oqituvchi VALUES (1, 'Dilshod', '+998901234567', ?, ?)", (maosh, foiz)
    )
    connection.execute("INSERT INTO appone_oqituvchi_fani VALUES (1, 1, 1)")
    connection.execute("INSERT INTO apptwo_guruh VALUES (1, 'Mat-1', ?, 300000, 0)", (daraja,))
    connection.executemany(
        "INSERT INTO appone_fan_guruh (fan_id, guruh_id) VALUES (?,?)",
        [(1, 1)] if fan_guruh is None else fan_guruh,
    )
    connection.executemany(
        "INSERT INTO apptwo_guruh_oquvchi (guruh_id, oquvchi_id) VALUES (?,?)",
        [(1, 1), (1, 2)] if guruh_oquvchi is None else guruh_oquvchi,
    )
    connection.executemany(
        "INSERT INTO apptwo_tolov (id, oquvchi_id, summa, oqituvchi_id, guruh_id, fan_id, oy, sana) "
        "VALUES (?,?,?,?,?,?,?,?)",
        [
            (1, 1, 300000, 1, 1, 1, "May", "2025-05-06 10:00:00.000000"),
            (2, 2, 300000, 1, 1, 1, "May", "2025-05-07 09:30:00.000000"),
        ]
        if tolovlar is None
        else tolovlar,
    )
    connection.executemany(
        "INSERT INTO appone_chiqimlar (id, oqituvchi_id, sana, summa, oy) VALUES (?,?,?,?,?)",
        [(1, 1, "2025-05-30", 200000, "Decabr")] if chiqimlar is None else chiqimlar,
    )
    connection.commit()
    connection.close()
    return path
