from queue import Queue

class STCommunicator:
    """Streamlit thread ve asenkron işlem iletişim sınıfı"""
    
    # Veri yapıları
    results : Queue[dict] = Queue()
    test_run_states : Queue[bool] = Queue()
    
    # Durum değişkenleri
    active_threads : int = 0
    is_processing : bool = False
    all_results_received : bool = False
    last_update_time : float = 0
    
    @classmethod
    def reset(cls):
        """Tüm durum ve veri yapılarını sıfırla"""
        # Queue'ları temizle
        while not cls.results.empty():
            cls.results.get()
        
        while not cls.test_run_states.empty():
            cls.test_run_states.get()
            
        # Değişkenleri sıfırla
        cls.active_threads = 0
        cls.is_processing = False
        cls.all_results_received = False
        cls.last_update_time = 0