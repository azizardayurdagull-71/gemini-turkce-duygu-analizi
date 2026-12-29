"""
Türkçe Duygu Analizi Çekirdek Modülü
Google Gemini API kullanarak verilen Türkçe metnin duygusunu (Olumlu, Olumsuz, Nötr),
güven skorunu (0.0 - 1.0) ve güven düzeyini ("emin" / "emin değil") döndürür.

Hata ve limit yönetimi:
- Boş girdi / boş API yanıtı kontrolü
- Eksik veya geçersiz API anahtarı kontrolü (401 / 403 / API_KEY_INVALID)
- Kota / hız sınırı aşımı kontrolü (429 / RESOURCE_EXHAUSTED)
"""

import json
import os
from typing import Any, Dict

from dotenv import load_dotenv
from google import genai
from google.genai import errors, types

# .env dosyasındaki ortam değişkenlerini yükle (API anahtarı koda yazılmaz)
load_dotenv()

# --- Yapılandırma Sabitleri (Sunumda kolayca değiştirilebilir parametreler) ---
MODEL_ADI = "gemini-2.5-flash"
GUVEN_ESIGI = 0.70  # Bu değerin altındaki tahminlerde "emin değilim" uyarısı verilir
TEMPERATURE = 0.2   # Düşük sıcaklık daha tutarlı ve deterministik yanıtlar üretir


def analiz_et(metin: str, api_anahtari: str | None = None) -> Dict[str, Any]:
    """
    Verilen Türkçe metni Gemini API ile analiz eder.

    Dönüş sözlüğü (dict):
        - durum: "basarili" veya "hata"
        - duygu: "Olumlu", "Olumsuz", "Nötr" (başarılıysa)
        - guven_skoru: 0.0 ile 1.0 arası float
        - guven_duzeyi: "emin" veya "emin değil"
        - emin_degil_uyarisi: bool (güven düşükse True)
        - gerekce: Modelin kısa açıklaması
        - mesaj: Kullanıcıya gösterilecek bilgi/hata mesajı
        - hata_kodu: Hata durumunda hata türü
    """
    # 1. Boş girdi kontrolü (gereksiz API çağrısını önler)
    if not metin or not metin.strip():
        return {
            "durum": "hata",
            "hata_kodu": "BOS_GIRDI",
            "mesaj": "Lütfen analiz edilecek boş olmayan bir Türkçe metin girin.",
        }

    # 2. API anahtarını ortam değişkeninden veya parametreden al
    anahtar = (api_anahtari or os.getenv("GEMINI_API_KEY", "")).strip()
    if not anahtar or anahtar == "buraya_kendi_gemini_api_anahtarinizi_yazin":
        return {
            "durum": "hata",
            "hata_kodu": "ANAHTAR_EKSIK",
            "mesaj": (
                "GEMINI_API_KEY bulunamadı. Lütfen .env dosyasını oluşturup "
                "Google AI Studio'dan aldığınız ücretsiz anahtarı ekleyin."
            ),
        }

    # 3. Sistem ve kullanıcı istemini (prompt) hazırla
    sistem_talimati = (
        "Sen bir Türkçe duygu analizi uzmanısın. "
        "Verilen metni analiz et ve YALNIZCA geçerli bir JSON nesnesi döndür. "
        "JSON şu alanları içermelidir:\n"
        '- "duygu": "Olumlu", "Olumsuz" veya "Nötr"\n'
        '- "guven_skoru": 0.0 ile 1.0 arasında ondalıklı sayı (ör. 0.88)\n'
        '- "guven_duzeyi": Eğer metin çok belirsiz, alaycı (ironik) veya çelişkiliyse '
        '"emin değil", netse "emin"\n'
        '- "gerekce": Kararını açıklayan 1-2 cümlelik kısa Türkçe açıklama.'
    )

    try:
        # 4. Gemini istemcisini oluştur ve isteği gönder
        client = genai.Client(api_key=anahtar)
        yanit = client.models.generate_content(
            model=MODEL_ADI,
            contents=f"Analiz edilecek metin:\n\"\"\"{metin.strip()}\"\"\"",
            config=types.GenerateContentConfig(
                system_instruction=sistem_talimati,
                temperature=TEMPERATURE,
                response_mime_type="application/json",
            ),
        )

        # 5. Boş yanıt kontrolü
        ham_metin = getattr(yanit, "text", None)
        if not ham_metin or not ham_metin.strip():
            return {
                "durum": "hata",
                "hata_kodu": "BOS_YANIT",
                "mesaj": "Modelden boş yanıt döndü. Lütfen metni düzenleyip tekrar deneyin.",
            }

        # 6. JSON ayrıştırma
        veri = json.loads(ham_metin)
        duygu = str(veri.get("duygu", "Bilinmiyor")).strip()
        gerekce = str(veri.get("gerekce", "Açıklama sağlanmadı.")).strip()

        try:
            guven_skoru = float(veri.get("guven_skoru", 0.0))
        except (TypeError, ValueError):
            guven_skoru = 0.0
        guven_skoru = max(0.0, min(1.0, guven_skoru))

        model_guveni = str(veri.get("guven_duzeyi", "emin değil")).strip().lower()

        # 7. Güven eşiği kontrolü: Skor eşiğin altındaysa veya model "emin değil" dediyse uyar
        emin_degil_uyarisi = (guven_skoru < GUVEN_ESIGI) or ("emin değil" in model_guveni)
        son_guven_duzeyi = "emin değil" if emin_degil_uyarisi else "emin"

        return {
            "durum": "basarili",
            "duygu": duygu,
            "guven_skoru": round(guven_skoru, 2),
            "guven_duzeyi": son_guven_duzeyi,
            "emin_degil_uyarisi": emin_degil_uyarisi,
            "gerekce": gerekce,
            "mesaj": "Analiz başarıyla tamamlandı.",
        }

    except json.JSONDecodeError:
        return {
            "durum": "hata",
            "hata_kodu": "JSON_HATASI",
            "mesaj": "Model yanıtı beklenen JSON formatında değildi. Lütfen tekrar deneyin.",
        }

    except errors.APIError as e:
        hata_metni = str(e)
        durum_kodu = getattr(e, "code", None)

        # 429: Hız sınırı / kota aşımı
        if durum_kodu == 429 or "429" in hata_metni or "RESOURCE_EXHAUSTED" in hata_metni:
            return {
                "durum": "hata",
                "hata_kodu": "429_KOTA_ASIMI",
                "mesaj": (
                    "API hız/kota sınırına ulaşıldı (429). "
                    "Ücretsiz planda kısa bir süre (ör. 30-60 saniye) bekleyip tekrar deneyin."
                ),
            }

        # 401 / 403 / Geçersiz anahtar
        if (
            durum_kodu in (401, 403)
            or "API_KEY_INVALID" in hata_metni
            or "PERMISSION_DENIED" in hata_metni
        ):
            return {
                "durum": "hata",
                "hata_kodu": "ANAHTAR_HATASI",
                "mesaj": (
                    "API anahtarı geçersiz veya yetkisiz. "
                    ".env dosyasındaki GEMINI_API_KEY değerini kontrol edin."
                ),
            }

        return {
            "durum": "hata",
            "hata_kodu": f"API_HATASI_{durum_kodu or 'BILINMEYEN'}",
            "mesaj": f"Gemini API hatası oluştu: {hata_metni}",
        }

    except Exception as e:
        return {
            "durum": "hata",
            "hata_kodu": "BEKLENMEYEN_HATA",
            "mesaj": f"Beklenmeyen bir hata oluştu: {e}",
        }


if __name__ == "__main__":
    print("=== Türkçe Duygu Analizi (Komut Satırı Modu) ===")
    ornek = input("Analiz edilecek Türkçe metni yazın: ")
    sonuc = analiz_et(ornek)
    print(json.dumps(sonuc, ensure_ascii=False, indent=2))
