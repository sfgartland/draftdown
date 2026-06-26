import argparse
import json
import os
import requests
import sys
import time
from pathlib import Path
from typing import List, Dict, Any

# Ensure we can import draftdown from the same directory
sys.path.insert(0, str(Path(__file__).parent))
import draftdown

API_URL = "https://api.gowinston.ai/v2/ai-content-detection"
# Winston allows up to 200,000 characters (approx 30,000 words).
# But for reliability and section-by-section grouping, we keep a modest chunk limit.
CHUNK_WORD_LIMIT = 5000 

def count_words(text: str) -> int:
    return len(text.split())

def chunk_text(text: str, max_words: int = CHUNK_WORD_LIMIT) -> List[str]:
    """Splits text into chunks of roughly max_words, breaking at paragraphs."""
    paragraphs = text.split('\n')
    chunks = []
    current_chunk = []
    current_word_count = 0

    for p in paragraphs:
        p_word_count = count_words(p)
        
        if p_word_count > max_words:
            # If a single paragraph is longer than max_words, split it by words
            words = p.split()
            for i in range(0, len(words), max_words):
                sub_chunk = " ".join(words[i:i + max_words])
                chunks.append(sub_chunk)
            continue
            
        if current_word_count + p_word_count > max_words:
            chunks.append("\n".join(current_chunk))
            current_chunk = [p]
            current_word_count = p_word_count
        else:
            current_chunk.append(p)
            current_word_count += p_word_count

    if current_chunk:
        chunks.append("\n".join(current_chunk))
        
    # Merge trailing chunk if it's too small (prevents API errors without losing data)
    if len(chunks) > 1 and count_words(chunks[-1]) < 10:
        tiny_last_chunk = chunks.pop()
        chunks[-1] += "\n" + tiny_last_chunk
        
    return chunks

def scan_chunk(api_key: str, content: str) -> Dict[str, Any]:
    """Sends a single chunk to the Winston AI API."""
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }
    payload = {
        "text": content,
        "sentences": True,
        "language": "en"
    }
    
    response = requests.post(API_URL, headers=headers, json=payload)
    response.raise_for_status()
    return response.json()

def process_section(section: draftdown.Section, api_key: str, all_raw_data: list, stats: dict):
    """Recursively processes sections from the draftdown AST."""
    # Combine the lines for this section
    text = "\n".join(section.content_lines).strip()
    section_title = f"{'#' * section.level} {section.title}".strip() if section.level > 0 else "Root"
    
    words_in_section = count_words(text)
    
    # Only scan if the section has enough content to be evaluated effectively (Winston minimum is 300 characters)
    if len(text) >= 300:
        chunks = chunk_text(text)
        for i, chunk in enumerate(chunks, 1):
            char_count = len(chunk)

            # Winston AI requires a minimum of 300 characters per request.
            if char_count < 300:
                print(f"  -> Skipping: [{section_title}] Chunk {i}/{len(chunks)} has only {char_count} characters (minimum 300 required).")
                continue

            words_in_chunk = count_words(chunk)
            print(f"  -> Scanning: [{section_title}] Chunk {i}/{len(chunks)} ({words_in_chunk} words, {char_count} chars)...", end="", flush=True)
            
            try:
                result = scan_chunk(api_key, chunk)
                all_raw_data.append({
                    "section_title": section_title,
                    "section_level": section.level,
                    "chunk_index": i,
                    "word_count": words_in_chunk,
                    "response": result
                })
                
                # Extract score for calculating overall average
                # Note: Winston AI score is typically an integer 0-100 where higher = human.
                if "score" in result:
                    stats['total_human_score'] += result["score"]
                
                stats['total_chunks_processed'] += 1
                stats['total_words_scanned'] += words_in_chunk
                
                print(" Done.")
                
                # Rate limit backoff
                time.sleep(1.5)
            except requests.exceptions.HTTPError as e:
                print(f" HTTP Error: {e}")
                if e.response is not None:
                    print(f"     Details: {e.response.text}")
            except Exception as e:
                print(f" Error: {e}")

    # Process child sections
    for child in section.children:
        process_section(child, api_key, all_raw_data, stats)

def main():
    parser = argparse.ArgumentParser(description="Winston AI Scanner for Large Documents using DraftDown AST")
    parser.add_argument("file", help="Path to the text file to scan")
    parser.add_argument("--api-key", required=True, help="Your Winston AI API Key")
    parser.add_argument("--output", default="winston_scan_results.json", help="Path to save raw JSON output")
    
    args = parser.parse_args()

    if not os.path.exists(args.file):
        print(f"Error: File '{args.file}' not found.")
        return

    with open(args.file, "r", encoding="utf-8") as f:
        full_text = f.read()

    print(f"Parsing document: {args.file} with draftdown...")
    root_section = draftdown.parse_markdown(full_text)

    all_raw_data = []
    stats = {
        'total_human_score': 0.0,
        'total_chunks_processed': 0,
        'total_words_scanned': 0
    }

    print("Scanning sections...")
    process_section(root_section, args.api_key, all_raw_data, stats)

    # Output generation
    if stats['total_chunks_processed'] > 0:
        avg_human_score = stats['total_human_score'] / stats['total_chunks_processed']
        
        summary = {
            "average_human_score_percentage": round(avg_human_score, 2),
            "total_words_scanned": stats['total_words_scanned'],
            "chunks_processed": stats['total_chunks_processed']
        }

        final_output = {
            "summary": summary,
            "section_results": all_raw_data
        }

        # Save to file
        with open(args.output, "w", encoding="utf-8") as f:
            json.dump(final_output, f, indent=2)

        print("\n=== Scan Summary ===")
        print(f"Total Words Scanned: {stats['total_words_scanned']}")
        print(f"Average Human Score: {summary['average_human_score_percentage']}% (0% = AI, 100% = Human)")
        print(f"Raw data grouped by section saved to: {args.output}")
    else:
        print("\nNo sections with enough words were found to scan (minimum 10 words per section).")

if __name__ == "__main__":
    main()
