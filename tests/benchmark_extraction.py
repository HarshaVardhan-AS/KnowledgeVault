import time
from doc_parser import extract_text

PDF_PATH = r"C:\Users\Harsha1\Downloads\ocr_test2.pdf"

runs = 3
times = []

for i in range(runs):
    start = time.perf_counter()

    text = extract_text(PDF_PATH)

    elapsed = time.perf_counter() - start
    times.append(elapsed)

    print(f"Run {i + 1}: {elapsed:.3f}s")
    print(f"Characters extracted: {len(text)}")

print("\n--- Results ---")
print(f"Min:  {min(times):.3f}s")
print(f"Mean: {sum(times) / len(times):.3f}s")
print(f"Max:  {max(times):.3f}s")