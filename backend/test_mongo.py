import os
from pymongo import MongoClient
from pymongo.errors import ConnectionFailure

# GÜVENLİK UYARISI: Bağlantı dizesini asla doğrudan koda yazma.
# Ortam değişkeni (environment variable) olarak sakla.
# Örnek olarak şimdilik burada tanımlıyoruz.
# connection_string = os.getenv("MONGO_URI")
connection_string = "mongodb+srv://atakantutuncu_db_user:FHbGw78jU2XiEDT8@llm-testing.vxxdeik.mongodb.net/"

try:
    # İstemciyi oluştur
    client = MongoClient(connection_string)

    # Bağlantıyı doğrula
    client.admin.command('ping')
    print("✅ MongoDB bağlantısı başarılı!")

    # Veritabanı ve koleksiyonlarla işlem yapmaya başlayabilirsin
    # db = client.get_database('veritabani_adi')
    # collection = db.get_collection('koleksiyon_adi')
    # print(f"Koleksiyonlar: {db.list_collection_names()}")

except ConnectionFailure as e:
    print(f"❌ MongoDB bağlantısı başarısız: {e}")
except Exception as e:
    print(f"Bir hata oluştu: {e}")