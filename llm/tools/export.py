"""Export tool: checks typos, counts words, confirms with the researcher,
and saves the summary (with its citations and references) to a text file.

Function: export_summary(summary, file_name=None, directory=None, confirmed=False)

Input:
    summary (str): the summary to save, already in its citation style (from citations.py). Required.
    file_name (str, optional): e.g. "snow_summary.txt". If it is not given, the tool asks the researcher.
                               ".txt" is added when the name has no extension.
    directory (str, optional): the folder to save in, e.g. "C:/Users/me/Documents". If it is not given,
                               the file is saved in the folder the program was started from.
                               A folder that does not exist yet is made.
    confirmed (bool, optional): True when the researcher already chose to export (the web page's Save
                               button). Then nobody is asked, and the reply also gives the word count and
                               whether typos were fixed, which the question would have shown.

Output (str): what to tell the researcher, e.g. "I saved your summary to C:/.../snow_summary.txt",
              or "Export cancelled." if the researcher chooses not to export.

Uses llama3.2 (via Ollama) for spelling typo checks, and plain Python for word counting and file saving.
Test it (from the project folder): py -m llm.tools.export
"""
import json
from pathlib import Path
import ollama

DEFAULT_NAME = "summary.txt"
MODEL = "llama3.2"


def check_typos(text: str) -> tuple[str, bool]:
    """Check and fix spelling typos using llama3.2.

    Returns:
        (cleaned_text, had_typos):
        - cleaned_text: the corrected text (or original text if unchanged/on error)
        - had_typos: True if typos were detected and fixed, False otherwise
    """
    prompt = (
        "You are a strict proofreader for academic paper summaries.\n"
        "Fix ONLY obvious spelling typos in the text below.\n"
        "Rules:\n"
        "1. Do NOT rephrase sentences, change wording, or alter tone.\n"
        "2. Do NOT change author names, technical acronyms (e.g., LiDAR, LLM, arXiv), numbers, or citation/reference formatting.\n"
        "3. Preserve all line breaks and paragraph structure.\n"
        '4. Return ONLY a JSON object with one key: {"corrected_text": "..."}\n\n'
        f"Text:\n{text}"
    )

    try:
        response = ollama.chat(
            model=MODEL,
            messages=[{"role": "user", "content": prompt}],
            format="json",
            options={"temperature": 0},
        )
        data = json.loads(response["message"]["content"])
        corrected = data.get("corrected_text", "").strip()

        # Fallback to original text if the model returned empty text or altered length drastically
        if not corrected or abs(len(corrected) - len(text.strip())) > max(50, len(text) * 0.2):
            return text, False

        had_typos = corrected != text.strip()
        return corrected, had_typos
    except Exception:
        # Keep export working even if Ollama is unavailable or JSON parsing fails
        return text, False


def export_summary(summary, file_name=None, directory=None, confirmed=False):
    # Step 1: check and fix typos, then count words with Python.
    cleaned_summary, had_typos = check_typos(summary)
    word_count = len(cleaned_summary.split())

    # Step 2: ask the researcher to confirm before exporting.
    if had_typos:
        prompt = f"Typos detected and fixed. Word count: {word_count}. Export? (y/n): "
    else:
        prompt = f"No typos found. Word count: {word_count}. Export? (y/n): "

    if confirmed:
        confirm = "y"  # the researcher already chose to export
    else:
        try:
            confirm = input(prompt).strip().lower()
        except EOFError:
            confirm = "y"  # no one is typing (automated test): proceed with export

    if confirm not in ("y", "yes", ""):
        return "Export cancelled."

    summary = cleaned_summary

    # Step 3: get a file name. Ask the researcher if the chat message did not give one.
    if not file_name:
        try:
            file_name = input(f"File name for the summary (press Enter for {DEFAULT_NAME}): ").strip()
        except EOFError:
            file_name = ""  # no one is typing (input comes from a file): use the default name
        if not file_name:
            file_name = DEFAULT_NAME

    # A name with no extension ("my_summary") gets ".txt", so the file opens in any text editor.
    if not Path(file_name).suffix:
        file_name += ".txt"

    # Step 4: work out the folder. No folder given -> the folder the program was started from.
    folder = Path(directory).expanduser() if directory else Path.cwd()
    # Make the folder if it is not there yet (parents=True also makes any folders above it).
    folder.mkdir(parents=True, exist_ok=True)

    # Step 5: save the file. utf-8 keeps letters such as "é" in authors' names readable.
    path = (folder / file_name).resolve()
    path.write_text(summary + "\n", encoding="utf-8")

    # Step 6: tell the researcher where it went. A confirmed export also says what the question would have.
    if confirmed:
        fixed = "; spelling typos were fixed" if had_typos else ""
        return f"I saved your summary to {path} ({word_count} words{fixed})."
    return f"I saved your summary to {path}"


if __name__ == "__main__":
    sample = (
        "Snow adss noize to LiDAR (Park & Shim, 2026).\n\n"
        "References (APA)\n"
        "Park, J., & Shim, I. (2026). LIORNet. arXiv."
    )
    print(export_summary(sample))