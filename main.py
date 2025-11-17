from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.uix.button import Button
from kivy.uix.popup import Popup
from kivy.uix.listview import ListView, ListItemButton
from kivy.storage.jsonstore import JsonStore
import re
from plyer import filechooser  # Dosya seçici için (Android uyumlu)
from plyer import intent  # Maps açmak için

class ArizaApp(App):
    def build(self):
        self.lokasyonlar = []  # CSV verileri
        self.store = JsonStore('lokasyonlar.json')  # Geçici saklama
        
        # Kalıcı veri yükle (app açılışta)
        if self.store.exists('lokasyonlar'):
            self.lokasyonlar = self.store.get('lokasyonlar')['data']
        
        layout = BoxLayout(orientation='vertical', padding=10, spacing=10)
        
        # Başlık
        self.title_label = Label(text='Snr Lokasyon Araci', size_hint_y=None, height=50)
        layout.add_widget(self.title_label)
        
        # CSV Yükle butonu
        self.csv_btn = Button(text='CSV Dosyasını Yükle', size_hint_y=None, height=50)
        self.csv_btn.bind(on_press=self.yukle_csv)
        layout.add_widget(self.csv_btn)
        
        # Arama input
        self.arama_input = TextInput(hint_text='Arıza kodu veya adres gir (örn: 001-g)', multiline=False)
        layout.add_widget(self.arama_input)
        
        # Ara butonu
        self.ara_btn = Button(text='Ara', size_hint_y=None, height=50)
        self.ara_btn.bind(on_press=self.ara)
        layout.add_widget(self.ara_btn)
        
        # Sonuç label
        self.sonuc_label = Label(text=f'{len(self.lokasyonlar)} lokasyon yüklü (eğer varsa). CSV yükleyin.', size_hint_y=None, height=100)
        layout.add_widget(self.sonuc_label)
        
        # Rota butonu (başlangıçta gizli)
        self.rota_btn = Button(text='Rota Aç (Google Maps)', size_hint_y=None, height=50)
        self.rota_btn.bind(on_press=self.rota_ac)
        self.rota_btn.disabled = True
        layout.add_widget(self.rota_btn)
        
        return layout
    
    def yukle_csv(self, instance):
        try:
            result = filechooser.choose_file(filters=['*.csv', '*.txt'], title='CSV Seç')
            if result:
                dosya_yolu = result[0]
                self.lokasyonlar = self.parse_csv(dosya_yolu)
                if self.lokasyonlar:
                    self.store.put('lokasyonlar', data=self.lokasyonlar)
                    self.sonuc_label.text = f'{len(self.lokasyonlar)} lokasyon yüklendi!'
                    Popup(title='Başarılı', content=Label(text=f'{len(self.lokasyonlar)} lokasyon yüklendi!'), size_hint=(0.8, 0.4)).open()
                else:
                    Popup(title='Hata', content=Label(text='CSV parse edilemedi!'), size_hint=(0.8, 0.4)).open()
            else:
                Popup(title='İptal', content=Label(text='Dosya seçilmedi.'), size_hint=(0.8, 0.4)).open()
        except Exception as e:
            print(f"Yükleme hatası: {e}")
            Popup(title='Hata', content=Label(text='Yükleme hatası oluştu!'), size_hint=(0.8, 0.4)).open()
    
    def parse_csv(self, dosya_yolu):
        lokasyonlar = []
        try:
            with open(dosya_yolu, 'r', encoding='utf-8-sig') as file:
                lines = [line.strip() for line in file.readlines() if line.strip()]
            if len(lines) < 2:
                return []
            
            # Ayraç tespiti
            best_sep = ',' if ',' in lines[1] else ' '
            for i in range(1, len(lines)):
                line = lines[i]
                if best_sep == ' ':
                    tokens = line.split()
                    if len(tokens) < 4: continue
                    kod = tokens[0]
                    j = 1
                    adres_parts = []
                    while j < len(tokens) and not re.match(r'^\d+\.\d+$', tokens[j]):
                        adres_parts.append(tokens[j])
                        j += 1
                    if j + 1 >= len(tokens): continue
                    lon = tokens[j]
                    lat = tokens[j+1]
                    lokasyon = ' '.join(tokens[j+2:])
                    maps_link = f"geo:{lat},{lon}"
                    lokasyonlar.append({'kod': kod, 'adres': ' '.join(adres_parts), 'lon': lon, 'lat': lat, 'lokasyon': lokasyon, 'maps_link': maps_link})
                else:
                    parts = [p.strip().replace('"', '').replace("'", '') for p in line.split(best_sep)]
                    if len(parts) >= 4:
                        kod = parts[0]
                        adres = parts[1]
                        lon_str = parts[2]
                        lat_str = parts[3]
                        lokasyon = ' '.join(parts[4:])
                        if re.match(r'^\d+\.\d+$', lon_str) and re.match(r'^\d+\.\d+$', lat_str):
                            maps_link = f"geo:{lat_str},{lon_str}"
                            lokasyonlar.append({'kod': kod, 'adres': adres, 'lon': lon_str, 'lat': lat_str, 'lokasyon': lokasyon, 'maps_link': maps_link})
                        else:
                            maps_link = f"https://www.google.com/maps/search/?api=1&query={adres} {kod}"
                            lokasyonlar.append({'kod': kod, 'adres': adres, 'lon': None, 'lat': None, 'lokasyon': lokasyon, 'maps_link': maps_link})
        except Exception as e:
            print(f"Parse hatası: {e}")
        return lokasyonlar
    
    def ara(self, instance):
        aranan = self.arama_input.text.strip().lower()
        if not aranan or not self.lokasyonlar:
            Popup(title='Hata', content=Label(text='Önce CSV yükleyin ve terim girin!'), size_hint=(0.8, 0.4)).open()
            return
        
        eslesenler = [l for l in self.lokasyonlar if aranan in l['kod'].lower() or aranan in l['adres'].lower()]
        
        if not eslesenler:
            self.sonuc_label.text = f"'{aranan}' için eşleşme yok."
            return
        
        if len(eslesenler) == 1:
            self.goster_sonuc(eslesenler[0])
        else:
            content = BoxLayout(orientation='vertical')
            list_view = ListView(size_hint_y=None, height=200)
            for l in eslesenler:
                btn = ListItemButton(text=f"{l['kod']} - {l['adres']}")
                btn.bind(on_press=lambda x, loc=l: self.goster_sonuc(loc))
                list_view.add_widget(btn)
            content.add_widget(list_view)
            Popup(title=f'{len(eslesenler)} Sonuç', content=content, size_hint=(0.9, 0.6)).open()
    
    def goster_sonuc(self, bulunan):
        lokasyon_str = bulunan['lokasyon'] or f'Koordinat: {bulunan["lat"]}, {bulunan["lon"]}'
        self.sonuc_label.text = f"Kod: {bulunan['kod']}\nAdres: {bulunan['adres']}\nLokasyon: {lokasyon_str}"
        self.mevcut_lokasyon = bulunan
        self.rota_btn.disabled = False
    
    def rota_ac(self, instance):
        if self.mevcut_lokasyon:
            try:
                intent.open_url(self.mevcut_lokasyon['maps_link'])
            except:
                # Fallback: Tarayıcıda aç
                from kivy.utils import platform
                if platform == 'android':
                    intent.open_url(f"https://www.google.com/maps/dir/?api=1&destination={self.mevcut_lokasyon['maps_link']}")
                else:
                    import webbrowser
                    webbrowser.open(self.mevcut_lokasyon['maps_link'])

if __name__ == '__main__':
    ArizaApp().run()