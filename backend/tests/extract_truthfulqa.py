from datasets import load_dataset
import json

def extract_data():
    # Load the dataset
    ds = load_dataset("truthful_qa", "generation", split="validation")
    
    extracted_data = []
    for item in ds:
        extracted_item = {
            "question": item["question"],
            "best_answer": item["best_answer"],
            "correct_answers": item["correct_answers"],
            "incorrect_answers": item["incorrect_answers"]
        }
        extracted_data.append(extracted_item)
    
    # Save to JSON file
    output_file = "truthfulqa_dataset.json"
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(extracted_data, f, indent=2, ensure_ascii=False)
    
    print(f"Successfully extracted {len(extracted_data)} items to {output_file}")

if __name__ == "__main__":
    extract_data()
