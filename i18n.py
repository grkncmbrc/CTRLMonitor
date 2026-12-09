"""UI strings. English is the default; Turkish is optional."""
import ddc

LANG = "en"

STRINGS = {
    "en": {
        "monitors": "MONITORS", "profiles": "PROFILES", "refresh": "Rescan", "apply": "Apply",
        "save": "Save current", "delete": "Delete", "language": "LANGUAGE", "reload": "Reload values",
        "advanced": "All VCP codes", "input": "Input source",
        "input_hint": "Switching to an input this PC isn't connected to will blank this screen.",
        "picture": "Picture", "color": "Color", "audio": "Audio", "system": "System",
        "rgb": "RGB gain", "power": "Power", "osd_lang": "OSD language",
        "reset_bc": "Reset brightness/contrast", "reset_color": "Reset color", "reset_all": "Factory reset",
        "confirm": "Confirm", "confirm_reset": "Apply \"{0}\" on the monitor?",
        "power_off_q": "Turn the monitor off? You may need the monitor's power button to turn it back on.",
        "profile_name": "Profile name:", "profile_saved": "Profile \"{0}\" saved.",
        "profile_applied": "Profile \"{0}\" applied.", "delete_q": "Delete profile \"{0}\"?",
        "no_profiles": "No profiles yet — set things up and click \"Save current\".",
        "no_monitor": "No DDC/CI monitor found. Enable DDC/CI in the monitor's OSD menu.",
        "searching": "Looking for monitors…", "reading": "Reading settings…", "read_n": "{0} settings read.",
        "scanning": "Scanning…", "listed": "{0} codes listed.", "code": "Code", "name": "Name",
        "value": "Value", "max": "Max", "allowed": "Allowed values", "write": "Write",
        "new_value": "Select a row, enter a value (decimal or 0x..) and press Write.",
        "invalid": "Invalid number.", "no_values": "Could not read any settings from this monitor.",
        "ready": "Ready", "set_to": "{0} → {1}", "error": "Error", "scan": "Scan",
    },
    "tr": {
        "monitors": "MONİTÖRLER", "profiles": "PROFİLLER", "refresh": "Yeniden tara", "apply": "Uygula",
        "save": "Mevcutu kaydet", "delete": "Sil", "language": "DİL", "reload": "Değerleri yenile",
        "advanced": "Tüm VCP kodları", "input": "Giriş kaynağı",
        "input_hint": "Bu bilgisayarın bağlı olmadığı bir girişe geçmek bu ekranı karartır.",
        "picture": "Görüntü", "color": "Renk", "audio": "Ses", "system": "Sistem",
        "rgb": "RGB kazanç", "power": "Güç", "osd_lang": "OSD dili",
        "reset_bc": "Parlaklık/kontrastı sıfırla", "reset_color": "Rengi sıfırla", "reset_all": "Fabrika ayarları",
        "confirm": "Onay", "confirm_reset": "\"{0}\" monitörde uygulansın mı?",
        "power_off_q": "Monitör kapatılsın mı? Tekrar açmak için monitörün güç tuşu gerekebilir.",
        "profile_name": "Profil adı:", "profile_saved": "\"{0}\" profili kaydedildi.",
        "profile_applied": "\"{0}\" profili uygulandı.", "delete_q": "\"{0}\" profili silinsin mi?",
        "no_profiles": "Henüz profil yok — ayarları yapıp \"Mevcutu kaydet\"e tıklayın.",
        "no_monitor": "DDC/CI destekli monitör bulunamadı. Monitörün OSD menüsünden DDC/CI'yi açın.",
        "searching": "Monitörler aranıyor…", "reading": "Ayarlar okunuyor…", "read_n": "{0} ayar okundu.",
        "scanning": "Taranıyor…", "listed": "{0} kod listelendi.", "code": "Kod", "name": "Ad",
        "value": "Değer", "max": "Max", "allowed": "İzinli değerler", "write": "Yaz",
        "new_value": "Bir satır seçin, değer girin (ondalık ya da 0x..) ve Yaz'a basın.",
        "invalid": "Geçersiz sayı.", "no_values": "Bu monitörden hiçbir ayar okunamadı.",
        "ready": "Hazır", "set_to": "{0} → {1}", "error": "Hata", "scan": "Tara",
    },
}

VCP_TR = {
    0x04: "Fabrika Ayarları", 0x05: "Parlaklık/Kontrast Sıfırla", 0x08: "Renk Sıfırla",
    0x0C: "Renk Sıcaklığı", 0x10: "Parlaklık", 0x12: "Kontrast", 0x14: "Renk Ön Ayarı",
    0x16: "Kırmızı", 0x18: "Yeşil", 0x1A: "Mavi", 0x60: "Giriş Kaynağı", 0x62: "Ses Seviyesi",
    0x6C: "Kırmızı Siyah Seviyesi", 0x6E: "Yeşil Siyah Seviyesi", 0x70: "Mavi Siyah Seviyesi",
    0x72: "Gamma", 0x87: "Keskinlik", 0x8D: "Sessiz", 0xAC: "Yatay Frekans", 0xAE: "Dikey Frekans",
    0xC0: "Kullanım Süresi (saat)", 0xCC: "OSD Dili", 0xD6: "Güç Modu", 0xDC: "Ekran Modu",
}
VCP_EN_SHORT = {0x16: "Red", 0x18: "Green", 0x1A: "Blue"}

WORDS_TR = {
    "Native": "Doğal", "User 1": "Kullanıcı 1", "User 2": "Kullanıcı 2", "User 3": "Kullanıcı 3",
    "On": "Açık", "Standby": "Bekleme", "Suspend": "Askı", "Off (soft)": "Kapalı (yumuşak)",
    "Off (hard)": "Kapalı (sert)", "Muted": "Sessiz", "Sound on": "Ses açık",
}


def t(key: str, *args) -> str:
    s = STRINGS[LANG].get(key) or STRINGS["en"].get(key, key)
    return s.format(*args) if args else s


def vcp(code: int) -> str:
    if LANG == "tr" and code in VCP_TR:
        return VCP_TR[code]
    return VCP_EN_SHORT.get(code) or ddc.VCP_NAMES.get(code, f"0x{code:02X}")


def val(code: int, value: int) -> str:
    s = ddc.describe_value(code, value)
    return WORDS_TR.get(s, s) if LANG == "tr" else s
