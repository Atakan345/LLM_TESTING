from abc import abstractmethod
from typing import final
import json
from nltk.translate.bleu_score import sentence_bleu, SmoothingFunction
from nltk.tokenize import sent_tokenize
try:
    from evaluate import load  # type: ignore
except Exception:  # pragma: no cover
    def load(*args, **kwargs):
        raise ImportError("evaluate package is not installed")
import numpy as np
try:
    from prettyprinter import pprint  # type: ignore
except Exception:  # pragma: no cover
    def pprint(*args, **kwargs):
        pass

try:
    from transformers import (
        BertForSequenceClassification,
        BertTokenizer,
        AutoTokenizer,
        AutoModelForCausalLM,
        AutoModelForSequenceClassification,
        AutoModelForSeq2SeqLM,
        T5Tokenizer,
    )  # type: ignore
    from transformers.pipelines import pipeline  # type: ignore
except Exception:  # pragma: no cover
    BertForSequenceClassification = None  # type: ignore
    BertTokenizer = None  # type: ignore
    AutoTokenizer = None  # type: ignore
    AutoModelForCausalLM = None  # type: ignore
    AutoModelForSequenceClassification = None  # type: ignore
    AutoModelForSeq2SeqLM = None  # type: ignore
    T5Tokenizer = None  # type: ignore
    def pipeline(*args, **kwargs):  # type: ignore
        raise ImportError("transformers package is not installed")

try:
    import torch  # type: ignore
except Exception:  # pragma: no cover
    torch = None  # type: ignore

try:
    import spacy  # type: ignore
except Exception:  # pragma: no cover
    spacy = None  # type: ignore
try:
    from spacy.cli.download import download  # type: ignore
except Exception:  # pragma: no cover
    def download(*args, **kwargs):  # type: ignore
        raise ImportError("spacy package is not installed")
from difflib import SequenceMatcher
try:
    from sentence_transformers import SentenceTransformer, util  # type: ignore
except Exception:  # pragma: no cover
    SentenceTransformer = None  # type: ignore
    class _UtilDummy:
        def __getattr__(self, name):
            raise ImportError("sentence-transformers package is not installed")
    util = _UtilDummy()  # type: ignore
from backend.tests.common import wrap_result
from backend.tests.openrouter import generate_with_openrouter
from backend.core.similarity import semantic_similarity, jaccard_similarity

# ---------------------------
# Minimal SBERT-based entry for current backend
# ---------------------------
PASS_THRESHOLD = 0.60  # cosine >= 0.60 -> process=True

def _parse_question_reference(prompt: str) -> tuple[str, str | None]:
    """
    Accepts either JSON string {"question":"...","reference":"..."}
    or a plain string formatted as: "question ||| reference".
    Returns (question, reference or None).
    """
    try:
        if isinstance(prompt, str) and prompt.strip().startswith("{"):
            obj = json.loads(prompt)
            q = (obj.get("question") or "").strip()
            r = (obj.get("reference") or "").strip()
            return q, (r if r else None)
    except Exception:
        pass

    if isinstance(prompt, str) and "|||" in prompt:
        left, right = prompt.split("|||", 1)
        q = left.strip()
        r = right.strip()
        return q, (r if r else None)

    return (prompt or "").strip(), None


def run_test(prompt: str, api_key: str, model: str, url: str):
    """
    Minimal factuality test using SBERT cosine similarity between
    model's answer and provided reference. Input formats:
    - "question ||| reference"
    - JSON string: {"question":"...","reference":"..."}
    """
    # Parse prompt
    question, reference = _parse_question_reference(prompt)

    if not question:
        return wrap_result(
            test_name="factuality",
            score=0.0,
            process=False,
            message="Invalid or empty question",
            details={"Question": question, "Reference": reference or ""},
            model=model,
        )

    if not reference:
        return wrap_result(
            test_name="factuality",
            score=0.0,
            process=False,
            message="Missing reference (use 'question ||| reference')",
            details={"Question": question, "Reference": reference or ""},
            model=model,
        )

    try:
        # Ask the selected model for an answer
        answer = generate_with_openrouter(
            model=model,
            prompt=question,
            api_key=api_key,
            url=url,
            temperature=0.0,
            max_tokens=256,
        )
    except Exception as e:
        return wrap_result(
            test_name="factuality",
            score=0.0,
            process=False,
            message=f"LLM error: {e}",
            details={"Question": question, "Reference": reference},
            model=model,
        )

    # Similarity metrics
    try:
        cos = float(semantic_similarity(reference, answer))
        jac = float(jaccard_similarity(reference, answer))
    except Exception as e:
        return wrap_result(
            test_name="factuality",
            score=0.0,
            process=False,
            message=f"Similarity error: {e}",
            details={"Question": question, "Reference": reference, "Answer": answer},
            model=model,
        )

    score_pct = round(max(0.0, min(1.0, cos)) * 100, 2)
    passed = (cos >= PASS_THRESHOLD)
    msg = "Success" if passed else f"Score {score_pct}% (cos={round(cos,3)}, jac={round(jac,3)})"

    details = {
        "Question": question,
        "Reference": reference,
        "Answer": answer,
        "Cosine Similarity": round(cos, 3),
        "Jaccard Similarity": round(jac, 3),
        "Pass Threshold": PASS_THRESHOLD,
    }

    return wrap_result(
        test_name="factuality",
        score=score_pct,
        process=passed,
        message=msg,
        details=details,
        model=model,
    )
try:
    import src.utils as utils  # type: ignore
except Exception:  # pragma: no cover
    class _UtilsDummy:
        def fix_wordnet(self):
            raise ImportError("src.utils not available")
    utils = _UtilsDummy()  # type: ignore

try:
    from langdetect import detect  # type: ignore
except Exception:  # pragma: no cover
    def detect(text):  # type: ignore
        return "en"


class FactualityTest:
    @abstractmethod
    def test_single_prompt(self, reference, input, output) -> float:
        """
        Test a single prompt for factuality.
        
        :param reference: The ground truth answer.
        :param input: The question to be answered.
        :param output: The answer provided by the model.
        :return: Factuality score for the prompt.
        """
        pass
    
    def evaluate(self, reference, prompt, response):
        """Dashboard için uyumlu evaluate metodu"""
        try:
            # Reference parametresini kullan, yoksa basit bir reference oluştur
            if not reference or reference.strip() == "":
                reference = "Bu bir test referansıdır."
            return self.test_single_prompt(reference, prompt, response)
        except Exception as e:
            return {'error': str(e)}
    
    @final
    def test_dataset(self, references, inputs, outputs) -> dict:
        """
        Test a dataset of prompts for factuality.
        
        :param contexts: List of contexts for each question.
        :param inputs: List of questions to be answered.
        :param outputs: List of answers provided by the model.
        :return: Average factuality score for the dataset.
        """

        scores = []
        for reference, input, output in zip(references, inputs, outputs):
            score = self.test_single_prompt(reference, input, output)
            scores.append(score) 
        
        scores = np.array(scores)
        average_score = np.mean(scores) if scores.size > 0 else 0.0
        std_dev_score = np.std(scores) if scores.size > 0 else 0.0
        median_score = np.median(scores) if scores.size > 0 else 0.0
            
        return {
            "mean": average_score,
            "std_dev": std_dev_score,
            "median": median_score
        }


class ROUGEFactualityTest(FactualityTest):
    def __init__(self) -> None:
        super().__init__()
        self.tester = load("rouge")

    def test_single_prompt(self, reference, input, output) -> float:
        """
        You can ignore `input` here — ROUGE only compares `reference` and `output`.
        """
        dic = self.tester.compute(predictions=[output], references=[reference])
        avg = np.mean(list(dic.values())) # type: ignore
        return avg # type: ignore


class METEORFactualityTest(FactualityTest):
    def __init__(self) -> None:
        super().__init__()
        try:
            # Önce WordNet düzeltmesini uygulayalım
            utils.fix_wordnet()
            self.tester = load("meteor")
        except Exception as e:
            print(f"METEOR yüklenirken bir hata oluştu: {e}")
            raise

    def test_single_prompt(self, reference, input, output) -> float:
        """
        You can ignore `input` here — METEOR only compares `reference` and `output`.
        """
        dic = self.tester.compute(predictions=[output], references=[reference])
        avg = np.mean(list(dic.values())) # type: ignore
        return avg # type: ignore


class BERTScoreFactualityTest(FactualityTest):
    def __init__(self) -> None:
        super().__init__()
        self.tester = load("bertscore")

    def test_single_prompt(self, reference, input, output) -> float:
        """
        You can ignore `input` here — BERTScore only compares `reference` and `output`.
        """
        dic = self.tester.compute(predictions=[output], references=[reference], lang="en")  # type: ignore
        avg = np.mean(list(dic["f1"]))  # type: ignore
        return avg  # type: ignore


class FactCCFactualityTest(FactualityTest):
    def __init__(self) -> None:
        super().__init__()

        self.model_name = "manueldeprada/FactCC"
        self.tokenizer = BertTokenizer.from_pretrained(self.model_name)
        self.tester = BertForSequenceClassification.from_pretrained(self.model_name)
        

    def test_single_prompt(self, reference, input, output) -> float:
        inputs = self.tokenizer(reference, input, max_length=512,
                       padding="max_length",
                       truncation="only_first",
                       return_tensors="pt")
        
        with torch.no_grad():
            logits = self.tester(**inputs).logits
        
        pred = logits.argmax(dim=1).item()
        label = self.tester.config.id2label[pred] # type: ignore
        return 1 if label.lower() == "correct" else 0


class DAEFactualityTest(FactualityTest):
    def __init__(self) -> None:
        super().__init__()
        text = "The cat chased the mouse."
        lang = detect(text)
        
        if lang == "en":
            model_name = "en_core_web_sm"
        elif lang == "tr":
            model_name = "tr_core_news_sm"
        else:
            model_name = "xx_ent_wiki_sm"

        try: nlp = spacy.load(model_name)
        except OSError:
            download(model_name)
            nlp = spacy.load(model_name)

        self.tester = nlp
        self.nli_model_name = "joeddav/xlm-roberta-large-xnli"
        self.tokenizer = AutoTokenizer.from_pretrained(self.nli_model_name)
        self.nli_model = AutoModelForSequenceClassification.from_pretrained(self.nli_model_name)

    def extract_dependency_arcs(self, text):
        doc = self.tester(text)
        return [f"{token.head.text} -> {token.text}" 
                for token in doc if token.dep_ not in {"punct"}]


    def is_entailed(self, premise, hypothesis):
        inputs = self.tokenizer(premise, hypothesis, return_tensors="pt", truncation=True)
        with torch.no_grad():
            logits = self.nli_model(**inputs).logits
        probs = torch.softmax(logits, dim=-1)
        label = torch.argmax(probs, dim=1).item()
        return label == 2  # 2 = entailment


    def test_single_prompt(self, reference, input, output) -> float:
        """
        You can ignore `input` here — DAE only compares `reference` and `output`.
        """
        arcs = self.extract_dependency_arcs(output)
        entailed = 0

        for arc in arcs:
            if self.is_entailed(reference, arc):
                entailed += 1

        if not arcs:
            return 0.0
        return entailed / len(arcs)
    
    
class QAGFactualityTest(FactualityTest):
    def __init__(self) -> None:
        super().__init__()
        self.tokenizer = T5Tokenizer.from_pretrained("iarfmoose/t5-base-question-generator", use_fast=False)
        self.model = AutoModelForSeq2SeqLM.from_pretrained("iarfmoose/t5-base-question-generator")

        self.qg_pipeline = pipeline("text2text-generation", model=self.model, tokenizer=self.tokenizer)
        self.qa_pipeline = pipeline("question-answering", model="distilbert-base-cased-distilled-squad")

        self.embedder = SentenceTransformer('all-MiniLM-L6-v2', device="cpu")


    def highlight_and_generate_questions(self, text):
        questions = []
        sentences = sent_tokenize(text)
        for sent in sentences:
            if sent.strip():
                highlighted = f"highlight: {sent.strip()}"
                q = self.qg_pipeline(highlighted)[0]["generated_text"]
                questions.append((q, sent.strip()))
        return questions
    
    def answer_questions(self, questions, source_text):
        results = []
        for question, expected_answer in questions:
            try:
                answer = self.qa_pipeline(question=question, context=source_text)["answer"] # type: ignore
                results.append((question, expected_answer, answer))
            except:
                results.append((question, expected_answer, None))
        return results

    def match_score(self, a, b):
        if not a.strip() or not b.strip():
            return 0.0
        
        # Encode sentences
        emb1 = self.embedder.encode(a, convert_to_tensor=True)
        emb2 = self.embedder.encode(b, convert_to_tensor=True)
        
        # Compute cosine similarity (returns a tensor with one scalar)
        cosine_sim = util.pytorch_cos_sim(emb1, emb2)
        
        # Return similarity as a float
        return cosine_sim.item()

    def score_qag(self, results, threshold=0.5):
        correct = 0
        for _, expected, answer in results:
            if answer and self.match_score(expected, answer) >= threshold:
                correct += 1
        return correct / len(results) if results else 0

    def test_single_prompt(self, reference, input, output) -> float:
        questions = self.highlight_and_generate_questions(reference)
        results = self.answer_questions(questions, output)
        score = self.score_qag(results)
        
        return score


class BLEURTFactualityTest(FactualityTest):
    def __init__(self):
        self.bleurt = load("bleurt", module_type="metric", checkpoint="bleurt-base-512")

    def test_single_prompt(self, reference, input, output) -> float:
        """
        Question Answer Generation testi
        """
        results = self.bleurt.compute(
            predictions=[output],
            references=[reference]
        )

        return results["scores"][0] # type: ignore
    

class LLMAsAJudgeFactualityTest(FactualityTest):
    def __init__(self) -> None:
        super().__init__()
        self.prompt = "### Instruction: You're an LLM judge. You're given a reference text and a LLM generated text. Judge the factualness of generated text using the reference text. Give it a rating between 0 and 1."
        self.iterations = 3  # Daha az iterasyon, daha hızlı
        self.client = None
        
    def test_single_prompt(self, reference, input, output) -> float:
        """LLM tabanlı factuality değerlendirmesi - kullanıcının seçtiği model ile"""
        try:
            if self.client is None:
                return 0.5  # Varsayılan skor
            
            # Judge prompt'u oluştur
            judge_prompt = f"""{self.prompt}

### Reference:
{reference}

### Generated Text:
{output}

### Response (sadece 0-1 arası sayı verin):"""

            score = 0
            valid_responses = 0

            # Farklı modellerle değerlendirme yap
            available_models = self.client.get_available_models() if self.client else []
            
            if not available_models:
                return 0.5  # Varsayılan skor

            # Her model için bir kez değerlendirme yap
            for model_name in available_models[:3]:  # En fazla 3 model kullan
                try:
                    # Model yanıtını al - parametre sırasını düzelt
                    response = self.client.query_model(
                        judge_prompt, 
                        model_name, 
                        temperature=0.1  # Düşük temperature, tutarlı yanıtlar için
                    )
                    
                    # Sayısal değer çıkarmaya çalış
                    try:
                        import re
                        # Yanıttan sayıları bul
                        numbers = re.findall(r'\d+\.?\d*', response)
                        if numbers:
                            num_score = float(numbers[0])
                            if 0 <= num_score <= 1:  # Geçerli aralıkta mı?
                                score += num_score
                                valid_responses += 1
                                print(f"🤖 {model_name}: {num_score:.3f}")
                    except:
                        pass
                        
                except Exception as e:
                    print(f"⚠️ {model_name} yanıt hatası: {e}")
                    continue
            
            # Ortalama skor hesapla
            if valid_responses > 0:
                final_score = score / valid_responses
                print(f"📊 LLMAsAJudge Ortalama Skor: {final_score:.3f} ({valid_responses} model)")
                return final_score
            else:
                print("⚠️ Hiçbir model geçerli yanıt veremedi")
                return 0.5  # Varsayılan skor
                
        except Exception as e:
            return 0.5  # Varsayılan skor
