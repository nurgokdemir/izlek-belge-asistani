"""Fresh post-freeze cases. No OCR. Run with python scripts/postfreeze.py."""
import sys
import evaluate

evaluate.DOCUMENTS = {
    'kurs': 'Seramik kursu\nKurs eğitmeni Selin Acar.\nDersler her pazar saat 14.00’te başlar.\nKurs ücreti 900 TL.\nÖnlükler atölyeden ücretsiz temin edilir.',
    'kargo': 'Kargo bilgileri\nTakip numarası: TR-5083\nAlıcı: Can Eren\nTeslimat adresi: Gül Sokak 24, Bursa\nPaket ağırlığı: 4 kg',
    'garden': 'Community garden\nThe gate opens at 08:30.\nThe garden coordinator is Leah Hill.\nVisitors must leave bicycles outside the gate.\nThe annual membership fee is 40 USD.',
    'device': 'Pocket speaker\nThe battery lasts 9 hours per charge.\nA blinking blue light indicates pairing mode.\nThe warranty period is 2 years.\nThe case is made of metal.',
}
evaluate.CASES = [
    ('kurs','Kursun eğitmeni kim?', 'Selin Acar'),('kurs','Dersler kaçta başlıyor?', '14.00'),('kurs','Seramik kursunun ücreti ne kadar?', '900 TL'),('kurs','Önlüğü nereden alabilirim?', 'atölyeden'),('kurs','Kurs kaç hafta sürüyor?',None),
    ('kargo','Takip numaram nedir?', 'TR-5083'),('kargo','Alıcı kim?', 'Can Eren'),('kargo','Paket kaç kilo?', '4 kg'),('kargo','Teslimat adresi neresi?', 'Gül Sokak'),('kargo','Kargo ücreti kaç TL?', None),
    ('garden','When does the gate open?', '08:30'),('garden','Who is the garden coordinator?', 'Leah Hill'),('garden','Where should visitors leave their bicycles?', 'outside the gate'),('garden','How much is annual membership?', '40 USD'),('garden','When does the gate close?',None),
    ('device','How long does the battery last?', '9 hours'),('device','What does a flashing blue light mean?', 'pairing mode'),('device','What is the warranty period?', '2 years'),('device','What is the case made of?', 'metal'),('device','How long does charging take?',None),
]
if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    evaluate.main()
