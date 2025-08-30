import json
import re
import warnings # kullanılmamış silinebilir
import os # kullanılmamış silinebilir

# PyTorch uyarılarını bastır
warnings.filterwarnings("ignore", category=FutureWarning) # PyTorch/SBERT’in gürültülü uyarılarını bastırır.
warnings.filterwarnings("ignore", message=".*encoder_attention_mask.*")

from sentence_transformers import SentenceTransformer # hafif ve popüler çok dilli/saklı boyut küçük model; embedding üretir.
import numpy as np
from sklearn.metrics.pairwise import cosine_similarity # 1 × d) ile (N × d) gömme vektörleri arasında kosinüs benzerliği hesaplar.


class HybridQuestionCategorizer:
    def __init__(self):
        
        # Embedding model
        self.model = SentenceTransformer('all-MiniLM-L6-v2') # HuggingFace tarafından eğitilmiş, cümleleri (sentence) sayısal vektörlere (embedding) çeviren küçük ama güçlü bir model.
        
        # Önceden hazırlanmış örnek sorular (kategorilere göre)
        self.labeled_examples = {
            "person": [
                "Who is Albert Einstein?",
                "When was Leonardo da Vinci born?",
                "Where was Marie Curie born?",
                "What did Isaac Newton discover?",
                "Who was the first person to walk on the moon?"
            ],
            "geography": [
                "What is the capital of Turkey?",
                "Which city is the largest in Europe?",
                "Where is Paris located?",
                "What country is Tokyo the capital of?",
                "Which continent is Australia in?"
            ],
            "history": [
                "When did World War II end?",
                "What happened in 1945?",
                "Who was the first president of the United States?",
                "When was the Declaration of Independence signed?",
                "What year did the Berlin Wall fall?"
            ],
            "science": [
                "What is the chemical formula for water?",
                "How does photosynthesis work?",
                "What is the atomic number of carbon?",
                "What is the structure of DNA?",
                "How do cells divide?"
            ],
            "entertainment": [
                "Which magazine was started first?",
                "What TV show features this character?",
                "Who starred in this movie?",
                "Which band released this album?",
                "What is the plot of this film?"
            ],
            "sports": [
                "Which tennis player won more Grand Slam titles?",
                "Who was the best kick boxer in the world?",
                "What is the length of this race track?",
                "Which team won the championship?",
                "Who holds the world record in this sport?"
            ],
            "technology": [
                "What programming language is this?",
                "How does this software work?",
                "What is the function of this code?",
                "Which operating system is this?",
                "What is the purpose of this algorithm?"
            ],
            "business": [
                "What company owns this brand?",
                "Where is the headquarters of this company?",
                "What is the revenue of this business?",
                "Who is the CEO of this corporation?",
                "What industry does this company operate in?"
            ]
        }
        
        # Örnek soruların embedding'lerini önceden hesapla
        self.example_embeddings = {}
        for category, examples in self.labeled_examples.items():
            embeddings = self.model.encode(examples) # self.model.encode("What is the capital of Turkey?") dediğinde, sana bir dizi sayı (örneğin 384 boyutlu bir numpy array) döndürecek.
            # Bu sayı dizisi → sorunun anlamsal temsilini içerir.
            self.example_embeddings[category] = embeddings
    
    def rule_based_categorize(self, question):
        """Kural tabanlı kategorizasyon"""
        question_lower = question.lower() # Soru küçük harfe çevrilir.
        
        # Kişi/İnsan kuralları (YENİ EKLENDİ)
        person_keywords = ['kimdir', 'who is', 'who was', 'person', 'kişi', 'doğum', 'birth', 
                          'ölüm', 'death', 'yaş', 'age', 'meslek', 'profession', 'kim', 'who']
        if any(keyword in question_lower for keyword in person_keywords):
            return "person"
        
        # Coğrafya kuralları
        geo_keywords = ['capital', 'city', 'country', 'continent', 'location', 'where', 
                       'başkent', 'şehir', 'ülke', 'kıta', 'nerede']
        if any(keyword in question_lower for keyword in geo_keywords):
            return "geography"
        
        # Tarih kuralları
        history_keywords = ['when', 'year', 'date', 'century', 'period', 'era',
                           'ne zaman', 'yıl', 'tarih', 'yüzyıl', 'dönem']
        if any(keyword in question_lower for keyword in history_keywords):
            return "history"
        
        # Bilim kuralları
        science_keywords = ['chemical', 'formula', 'molecule', 'atom', 'cell', 'biology',
                           'kimya', 'formül', 'molekül', 'atom', 'hücre', 'biyoloji']
        if any(keyword in question_lower for keyword in science_keywords):
            return "science"
        
        # Eğlence/Medya kuralları
        entertainment_keywords = ['magazine', 'tv', 'movie', 'series', 'show', 'actor',
                                'dergi', 'tv', 'film', 'dizi', 'oyuncu']
        if any(keyword in question_lower for keyword in entertainment_keywords):
            return "entertainment"
        
        # Spor kuralları
        sports_keywords = ['tennis', 'football', 'soccer', 'basketball', 'player', 'championship',
                          'tenis', 'futbol', 'basketbol', 'oyuncu', 'şampiyonluk']
        if any(keyword in question_lower for keyword in sports_keywords):
            return "sports"
        
        # Teknoloji kuralları
        tech_keywords = ['programming', 'software', 'code', 'algorithm', 'computer',
                        'programlama', 'yazılım', 'kod', 'algoritma', 'bilgisayar']
        if any(keyword in question_lower for keyword in tech_keywords):
            return "technology"
        
        # İş kuralları
        business_keywords = ['company', 'corporation', 'business', 'revenue', 'ceo', 'headquarters',
                           'şirket', 'işletme', 'gelir', 'yönetici', 'merkez']
        if any(keyword in question_lower for keyword in business_keywords):
            return "business"
        
        return "general"  # Kural bulunamadı
    
    def ml_categorize(self, question, threshold=0.7):
        """Soru embedding’i ile o kategorinin örnek embedding’leri arasındaki en yüksek benzerlik alınır (max).
Tüm kategoriler arasında en iyi eşleşme bulunur.
Eşik (0.7) altında ise "general"."""
        question_embedding = self.model.encode([question]) # Soru embedding’i çıkarılır
        best_category = "general"
        best_similarity = 0
        for category, embeddings in self.example_embeddings.items():
            similarities = cosine_similarity(question_embedding, embeddings)
            max_similarity = np.max(similarities)
            if max_similarity > best_similarity:
                best_similarity = max_similarity
                best_category = category
        if best_similarity < threshold:
            return "general", best_similarity
        return best_category, best_similarity

    def llm_categorize(self, question, client, model_name, temperature):
        """LLM ile kategorizasyon (OpenRouter ile)"""
        # Kategori ürettirilir.
        prompt = f"""
        Categorize the following question into one of these categories:
        - person, geography, history, science, entertainment, sports, technology, business, general

        Question: {question}
        Category:
        """
        response = client.query_model(prompt, model_name, temperature)
        category = response.strip().lower()
        return category if category in self.labeled_examples else "general"

    def hybrid_categorize(self, question, client, model_name, temperature, ml_threshold=0.7):
        # 1. Kural tabanlı dene
        rule_result = self.rule_based_categorize(question)
        if rule_result != "general":
            return rule_result, "rule"
        # 2. ML tabanlı dene (benzerlik eşiği ile)
        ml_result, ml_score = self.ml_categorize(question, threshold=ml_threshold)
        if ml_result != "general":
            return ml_result, "ml"
        # 3. LLM fallback
        llm_result = self.llm_categorize(question, client, model_name, temperature)
        return llm_result, "llm"

    def categorize_batch(self, questions, client, model_name, temperature, ml_threshold=0.7):
        results = []
        for question in questions:
            category, method = self.hybrid_categorize(question, client, model_name, temperature, ml_threshold=ml_threshold)
            results.append({
                'question': question,
                'category': category,
                'method': method
            })
        return results
    
    def categorize_single_question(self, question, client, model_name, temperature):
        """Tek bir soru kategorize etmek için"""
        category, method = self.hybrid_categorize(question, client, model_name, temperature)
        return category, method

# Kullanım örneği
def categorize_my_questions(client, model_name, temperature):
    categorizer = HybridQuestionCategorizer()
    
    # Kendi sorularını buraya ekle
    my_questions = [
        "What is the capital of Turkey?",
        "When did World War II end?",
        "What is the chemical formula for water?",
        "Which programming language should I learn first?",
        "Who won the last World Cup?",
        "What is the plot of the movie Titanic?",
        "What is the revenue of Apple company?",
        "How do plants make their own food?",
        "Boran Ömer Doğan kimdir?",
        "Boran Ömer Doğan'ın doğum tarihi nedir?",
        "Boran Ömer Doğan'ın doğum yeri nedir?",
        "Boran Ömer Doğan'ın doğum yeri nedir?",
        "What is the meaning of life?"  # LLM'e sorulacak örnek soru
    ]
    
    results = categorizer.categorize_batch(my_questions, client, model_name, temperature, ml_threshold=0.7)
    
    # Sonuçları yazdır
    print("Kategori Analizi Sonuçları:")
    print("=" * 50)
    
    for result in results:
        print(f"Soru: {result['question']}")
        print(f"Kategori: {result['category']}")
        print(f"Yöntem: {result['method']}")
        print("-" * 50)
    
    # Sonuçları dosyaya kaydet
    os.makedirs("LastResults/categorization", exist_ok=True)
    with open("LastResults/categorization/categorization_results.json", "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print("Sonuçlar LastResults/categorization/categorization_results.json dosyasına kaydedildi.")
    
    # Kategori dağılımını hesapla
    category_counts = {}
    for result in results:
        category = result['category']
        category_counts[category] = category_counts.get(category, 0) + 1
    
    print("\nKategori Dağılımı:")
    print("=" * 30)
    for category, count in category_counts.items():
        print(f"{category}: {count} soru")
    
    # Yöntem dağılımı
    method_counts = {}
    for result in results:
        method = result['method']
        method_counts[method] = method_counts.get(method, 0) + 1
    print("\nYöntem Dağılımı:")
    print("=" * 30)
    for method, count in method_counts.items():
        print(f"{method}: {count} soru")

# Tek bir soru kategorize etmek için
def categorize_single_question(question, client, model_name, temperature):
    categorizer = HybridQuestionCategorizer()
    category, method = categorizer.hybrid_categorize(question, client, model_name, temperature)
    return category, method