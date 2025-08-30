import os
import sys
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, project_root)

import threading
from typing import final
import json
from dev_streamlit_thread_communicator import STCommunicator
import datetime as dt
from pathlib import Path
from backbone import OUTPUT_DIR
import streamlit as st

class GenericTestModule:
    def __init__(self):
        self.name = "Generic Test Module"
        self.description = "Desciption of the test module"
        self.icon = "📊"

    def _run_test(self, client, models, prompt, temperature=0.7, max_tokens=500):
        """Generic test function to be overridden by subclasses"""
        raise NotImplementedError("This method should be overridden by subclasses")
    
    @final
    def run_test(self, client, models, prompt, temperature=0.7, max_tokens=500, save=True, **kwargs):
        """Testi çalıştırır"""
        results = None
        try:
            results = self._run_test(client, models, prompt, temperature, max_tokens, **kwargs)

        except Exception as e:
            results = {'error': f"{self.name} hatası: {str(e)}"}

        finally:
            if save:
                self._save_results(results)
            return results
        
    @final
    def run_test_async(self, client, models, prompt, temperature=0.7, max_tokens=500, save=True, **kwargs):
        STCommunicator.active_threads += 1
        STCommunicator.is_processing = True
        thread = threading.Thread(target=self._run_test_async, args=(client, models, prompt, temperature, max_tokens, save), kwargs=kwargs)
        thread.start()

    @final
    def _run_test_async(self, client, models, prompt, temperature=0.7, max_tokens=500, save=True, **kwargs):
        results = None

        try:
            STCommunicator.test_run_states.put(True)
            results = self.run_test(client, models, prompt, temperature, max_tokens, save, **kwargs)
            STCommunicator.test_run_states.get()
        except Exception as e:
            print(f"Error in {self.name} async run: {str(e)}")
            results = {self.name: {'error': f"Test hatası: {str(e)}"}}
        finally:
            STCommunicator.results.put({self.name: results})
            STCommunicator.active_threads -= 1
            # Tüm threadler bittiyse işlemi sonlandır
            if STCommunicator.active_threads == 0:
                print(f"Tüm threadler tamamlandı.")
                STCommunicator.is_processing = False
    
    @final
    def _save_results(self, results):
        # Sanitize test module name for folder name - replace spaces and special chars with underscores
        sanitized_name = self.name.replace(" ", "_").replace(":", "_").replace("/", "_").replace("\\", "_")
        path = OUTPUT_DIR / sanitized_name

        # Create the folder if doesn't exists
        os.makedirs(path, exist_ok=True)

        # Format the datetime with valid filename characters
        timestamp = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d_%H-%M-%S")
        
        # Dump results
        with open(path / f"{timestamp}.json", "w") as f:
            json.dump(results, f, indent=4)

    
    @final
    def create_input_component(self, **kwargs):
        with st.expander(f"{self.icon} {self.name}", expanded=True):
            inputs = self._create_input_component(**kwargs)
        
            self._create_example_box()
        return inputs

    def _create_input_component(self):
        return {}

    def _create_example_box(self):
        pass

    @final
    def create_results_box(self, results):
        with st.expander(f"{self.icon} {self.name} Sonuçları", expanded=True):
            self._create_results_box(results)

    def _create_results_box(self, results):
        pass