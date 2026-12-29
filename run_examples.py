"""
5 Örnek Türkçe Metin İçin Toplu Test ve Çıktı Üretici
Çalıştırıldığında outputs/ klasörüne CSV, JSON, Markdown tablo ve PNG grafik kaydeder.
"""

import json
import os
import time

import matplotlib.pyplot as plt
import pandas as pd

from analyzer import GUVEN_ESIGI, analiz_et

# Kişisel veri içermeyen 5 sentetik Türkçe test cümlesi
ORNEK_GIRDILER = [
    {
        "id": 1,
        "kategori": "Net Olumlu",
        "metin": "Yeni aldığım kulaklığın ses kalitesi beklediğimden çok daha iyi çıktı, çok memnunum.",
    },
    {
        "id": 2,
        "kategori": "Net Olumsuz",
        "metin": "Siparişim üç gün gecikti ve paket ezilmiş halde geldi, tam bir hayal kırıklığı.",
    },
    {
        "id": 3,
        "kategori": "Nötr / Bilgi",
        "metin": "Toplantı yarın saat 14.00'te ikinci kattaki konferans salonunda yapılacak.",
    },
    {
        "id": 4,
        "kategori": "İronik / Alaycı",
        "metin": "Harika, tam evden çıkarken yağmur başladı ve şemsiyem yine evde kaldı!",
    },
    {
        "id": 5,
        "kategori": "Karma / Belirsiz",
        "metin": "Filmin görsel efektleri çok başarılıydı ama senaryosu biraz zayıf kalmış.",
    },
]


def grafiği_kaydet(df: pd.DataFrame, cikti_yolu: str) -> None:
    """5 örneğin güven skorlarını ve güven eşiği çizgisini PNG grafiği olarak kaydeder."""
    plt.figure(figsize=(9, 5))
    renkler = [
        "#2ecc71" if not uyari else "#e67e22"
        for uyari in df["emin_degil_uyarisi"]
    ]
    etiketler = [f"Örnek {i}\n({kat})" for i, kat in zip(df["id"], df["kategori"])]

    cubuklar = plt.bar(etiketler, df["guven_skoru"], color=renkler, edgecolor="#2c3e50")
    plt.axhline(
        y=GUVEN_ESIGI,
        color="#e74c3c",
        linestyle="--",
        linewidth=1.5,
        label=f"Güven Eşiği ({GUVEN_ESIGI:.2f})",
    )

    for cubuk, skor in zip(cubuklar, df["guven_skoru"]):
        plt.text(
            cubuk.get_x() + cubuk.get_width() / 2,
            skor + 0.02,
            f"{skor:.2f}",
            ha="center",
            va="bottom",
            fontsize=10,
            fontweight="bold",
        )

    plt.ylim(0, 1.12)
    plt.ylabel("Güven Skoru (0.0 - 1.0)")
    plt.title("5 Örnek Türkçe Metin İçin Gemini API Güven Skorları")
    plt.legend(loc="upper right")
    plt.tight_layout()
    plt.savefig(cikti_yolu, dpi=150)
    plt.close()


def main() -> None:
    os.makedirs("outputs", exist_ok=True)
    sonuclar = []

    print("5 örnek metin Gemini API ile analiz ediliyor...\n")
    for ornek in ORNEK_GIRDILER:
        yanit = analiz_et(ornek["metin"])
        if yanit["durum"] == "hata":
            print(f"[HATA] Örnek {ornek['id']}: {yanit['mesaj']}")
            if yanit.get("hata_kodu") in ("ANAHTAR_EKSIK", "ANAHTAR_HATASI"):
                print("\nAPI anahtarı olmadan çıktı dosyaları oluşturulamaz. İşlem durduruldu.")
                return
            sonuclar.append(
                {
                    "id": ornek["id"],
                    "kategori": ornek["kategori"],
                    "metin": ornek["metin"],
                    "duygu": "HATA",
                    "guven_skoru": 0.0,
                    "guven_duzeyi": "emin değil",
                    "emin_degil_uyarisi": True,
                    "gerekce": yanit["mesaj"],
                }
            )
        else:
            print(
                f"[OK] Örnek {ornek['id']} ({ornek['kategori']}): "
                f"{yanit['duygu']} | Skor: {yanit['guven_skoru']} | "
                f"Güven: {yanit['guven_duzeyi']}"
            )
            sonuclar.append(
                {
                    "id": ornek["id"],
                    "kategori": ornek["kategori"],
                    "metin": ornek["metin"],
                    "duygu": yanit["duygu"],
                    "guven_skoru": yanit["guven_skoru"],
                    "guven_duzeyi": yanit["guven_duzeyi"],
                    "emin_degil_uyarisi": yanit["emin_degil_uyarisi"],
                    "gerekce": yanit["gerekce"],
                }
            )
        # Ücretsiz API hız sınırına (429) takılmamak için kısa bekleme
        time.sleep(1.0)

    df = pd.DataFrame(sonuclar)

    # 1. CSV çıktısı
    csv_yolu = os.path.join("outputs", "ornek_sonuclar.csv")
    df.to_csv(csv_yolu, index=False, encoding="utf-8-sig")

    # 2. JSON çıktısı
    json_yolu = os.path.join("outputs", "ornek_sonuclar.json")
    with open(json_yolu, "w", encoding="utf-8") as f:
        json.dump(sonuclar, f, ensure_ascii=False, indent=2)

    # 3. Markdown tablo çıktısı
    md_yolu = os.path.join("outputs", "ornek_sonuclar.md")
    with open(md_yolu, "w", encoding="utf-8") as f:
        f.write("# 5 Örnek Girdi ve Sonuç Tablosu\n\n")
        f.write("| # | Kategori | Metin | Duygu | Güven Skoru | Güven Düzeyi | Uyarı |\n")
        f.write("|---|---|---|---|---|---|---|\n")
        for s in sonuclar:
            uyari_metni = "Emin değilim" if s["emin_degil_uyarisi"] else "Yok"
            f.write(
                f"| {s['id']} | {s['kategori']} | {s['metin']} | "
                f"{s['duygu']} | {s['guven_skoru']:.2f} | {s['guven_duzeyi']} | {uyari_metni} |\n"
            )

    # 4. PNG grafik çıktısı
    png_yolu = os.path.join("outputs", "guven_grafigi.png")
    grafiği_kaydet(df, png_yolu)

    print("\nTüm çıktılar 'outputs/' klasörüne kaydedildi:")
    print(f"- {csv_yolu}")
    print(f"- {json_yolu}")
    print(f"- {md_yolu}")
    print(f"- {png_yolu}")


if __name__ == "__main__":
    main()
