"""
Türkçe Duygu Analizi Streamlit Web Arayüzü
Kullanıcıdan Türkçe metin alır, Gemini API üzerinden duygu ve güven düzeyini
analiz eder; güven düşükse "emin değilim" uyarısı gösterir.
"""

import streamlit as st

from analyzer import GUVEN_ESIGI, MODEL_ADI, analiz_et

# Sayfa yapılandırması
st.set_page_config(
    page_title="Türkçe Duygu Analizi | Gemini API",
    page_icon="💬",
    layout="centered",
)

# Başlık ve kısa açıklama
st.title("💬 Türkçe Duygu Analizi Mini Uygulaması")
st.caption(f"Model: `{MODEL_ADI}` | Güven Eşiği: `{GUVEN_ESIGI}`")

# Yan menü (Sidebar): Bilgilendirme ve etik/gizlilik uyarısı
with st.sidebar:
    st.header("Proje Bilgileri")
    st.write(
        "Bu uygulama, Google AI Studio üzerinden alınan ücretsiz Gemini API "
        "anahtarı ile Türkçe metinlerin duygu analizini yapar."
    )
    st.info(
        "🔒 **Etik ve Gizlilik Notu:**\n"
        "Lütfen T.C. kimlik no, telefon, e-posta veya şifre gibi "
        "kişisel/hassas veriler girmeyiniz."
    )
    st.markdown("---")
    st.write("**Sunum İpucu:**")
    st.write(
        f"Güven skoru `{GUVEN_ESIGI}` altındaysa veya model kararsızsa "
        "**'Emin değilim'** uyarısı gösterilir."
    )

# Hızlı test için örnek cümleler (sunumda kolaylık sağlar)
ORNEK_METINLER = {
    "Seçiniz...": "",
    "Olumlu Örnek": "Kargo çok hızlı geldi, ürünün kalitesi gerçekten harika!",
    "Olumsuz Örnek": "Uygulama sürekli çöküyor, müşteri hizmetlerine de ulaşamadım.",
    "Belirsiz / İronik Örnek": "Harika, yine otobüsü kıl payı kaçırdım, günüm şahane başladı!",
}

secilen_ornek = st.selectbox("Hızlı test için örnek seçin (isteğe bağlı):", list(ORNEK_METINLER.keys()))
varsayilan_metin = ORNEK_METINLER[secilen_ornek]

# Kullanıcı metin girişi
kullanici_metni = st.text_area(
    "Analiz edilecek Türkçe metni yazın:",
    value=varsayilan_metin,
    height=130,
    placeholder="Örn: Bugün hava çok güzel, yürüyüş yapmak harika hissettirdi.",
)

# Analiz butonu
if st.button("Duyguyu Analiz Et", type="primary", use_container_width=True):
    with st.spinner("Gemini API ile analiz ediliyor..."):
        sonuc = analiz_et(kullanici_metni)

    if sonuc["durum"] == "hata":
        st.error(f"**Hata ({sonuc.get('hata_kodu', 'GENEL')}):** {sonuc['mesaj']}")
    else:
        # Sonuç kartları (3 sütun)
        col1, col2, col3 = st.columns(3)
        col1.metric("Tahmin Edilen Duygu", sonuc["duygu"])
        col2.metric("Güven Skoru", f"{sonuc['guven_skoru']:.2f}")
        col3.metric("Güven Düzeyi", sonuc["guven_duzeyi"].upper())

        # Güven skoru görsel çubuğu
        st.progress(sonuc["guven_skoru"], text=f"Güven oranı: %{int(sonuc['guven_skoru'] * 100)}")

        # Düşük güven uyarısı
        if sonuc["emin_degil_uyarisi"]:
            st.warning(
                "⚠️ **Emin değilim:** Model bu metnin duygusundan yeterince emin değil "
                f"(Güven skoru {sonuc['guven_skoru']:.2f}, eşik {GUVEN_ESIGI:.2f}). "
                "Metin belirsiz, karmaşık veya ironik olabilir."
            )
        else:
            st.success("✅ Model tahmininden **emin**.")

        # Model gerekçesi
        st.markdown("**Modelin Gerekçesi:**")
        st.write(sonuc["gerekce"])
