"""
Run Hinglish Evaluation Across Models & With/Without Spelling Layer.
Outputs comprehensive benchmark metrics: WER, CER, Spelling Consistency, English Preservation.
"""

import json
from evidence.eval.eval_runner import run_evaluation, RESULTS_FILE

print("Running Hinglish Accuracy Benchmark across configurations...")

experiments = [
    ("tiny", False),
    ("tiny", True),
    ("mobiuslabsgmbh/faster-whisper-large-v3-turbo", False),
    ("mobiuslabsgmbh/faster-whisper-large-v3-turbo", True),
]

all_results = []

for model_name, use_spelling in experiments:
    label = f"{'turbo' if 'turbo' in model_name else model_name} + {'HinglishEngine' if use_spelling else 'Raw'}"
    print(f"Evaluating: {label}...")
    res = run_evaluation(model_name, use_spelling)
    all_results.append({
        "label": label,
        "model": model_name,
        "use_spelling_layer": use_spelling,
        "avg_wer": res["avg_wer"],
        "avg_cer": res["avg_cer"],
        "avg_spelling_consistency": res["avg_spelling_consistency"],
        "avg_english_preservation": res["avg_english_preservation"],
        "clips": res["clips"]
    })

with open(RESULTS_FILE, "w", encoding="utf-8") as f:
    json.dump(all_results, f, indent=2)

print("\n=== HINGLISH ACCURACY EVALUATION RESULTS ===")
print(f"{'Configuration':<35} | {'WER':<8} | {'CER':<8} | {'Spelling Cons':<14} | {'Eng Pres Rate':<14}")
print("-" * 88)
for r in all_results:
    print(f"{r['label']:<35} | {r['avg_wer']*100:>5.1f}%  | {r['avg_cer']*100:>5.1f}%  | {r['avg_spelling_consistency']*100:>12.1f}% | {r['avg_english_preservation']*100:>12.1f}%")
print("-" * 88)
