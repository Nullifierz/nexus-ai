import sys
from PyPDF2 import PdfReader

def extract(pdf_path, out_path):
    try:
        reader = PdfReader(pdf_path)
        text = []
        for i, page in enumerate(reader.pages):
            text.append(f"--- PAGE {i+1} ---")
            text.append(page.extract_text() or "")
        
        with open(out_path, "w", encoding="utf-8") as f:
            f.write("\n".join(text))
        print("Done")
    except Exception as e:
        print(f"ERROR: {e}")

if __name__ == '__main__':
    extract(sys.argv[1], sys.argv[2])
