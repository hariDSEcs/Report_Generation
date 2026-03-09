"""Test script to verify PDF text extraction"""
import os
import sys

# Add current directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from pypdf import PdfReader

# Find the latest PDF
pdf_dir = "pdf_outputs"
pdfs = [f for f in os.listdir(pdf_dir) if f.endswith(".pdf")]
latest_pdf = sorted(pdfs, reverse=True)[0] if pdfs else None

if latest_pdf:
    pdf_path = os.path.join(pdf_dir, latest_pdf)
    print(f"Reading: {pdf_path}")
    
    reader = PdfReader(pdf_path)
    print(f"Number of pages: {len(reader.pages)}")
    
    text = ""
    for i, page in enumerate(reader.pages):
        page_text = page.extract_text()
        if page_text:
            text += page_text + "\n"
        print(f"Page {i+1}: {len(page_text) if page_text else 0} chars")
    
    print(f"\nTotal text length: {len(text)} chars")
    print(f"\n--- First 500 chars ---")
    print(text[:500] if text else "No text extracted!")
else:
    print("No PDFs found")

