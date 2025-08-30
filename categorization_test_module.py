from question_cetegorization import HybridQuestionCategorizer
from generic_test_module import GenericTestModule
import streamlit as st

class CategorizationTestModule(GenericTestModule):
    def __init__(self):
        super().__init__()
        self.name = "Categorization Analysis"
        self.categorizer = HybridQuestionCategorizer()
    
    def _run_test(self, client, models, prompt, temperature=0.7, max_tokens=500):
        results = {
            "model_responses": {},
            "test_type": "categorization",
            "prompt": prompt
        }

        for model_name in models:
            try:
                cat, mt = self.categorizer.categorize_single_question(prompt, client, model_name, temperature)
                results["model_responses"][model_name] = cat

            except Exception as model_error:
                results["model_responses"][model_name] = f"Hata: {str(model_error)}"
                results["categorization_test"][model_name] = {"error": str(model_error)}
        
        return results
    
    def _create_input_component(self):
        inputs = {}

        prompt = st.text_area(
            label="Prompt",
            value="",
            placeholder="Metin girin...",
            height=150,
            key=f"prompt_{self.name}"
        )

        inputs["prompt"] = prompt

        return inputs
    

    def _create_results_box(self, results):
        st.markdown("#### Prompt")
        st.code(results["prompt"])
        for model_name, response in results["model_responses"].items():
            st.metric(model_name, response)

    def _create_example_box(self):
        st.text("Örnek Prompt")
        st.code("Hafta sonları gitar çalmayı çok seviyorum.")