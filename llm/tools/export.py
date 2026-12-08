"""Export tool: saves the summary (with its citations and references) to a text file.

Function: export_summary(summary, file_name=None, directory=None)

Input:
    summary (str): the summary to save, already in its citation style (from citations.py). Required.
    file_name (str, optional): e.g. "snow_summary.txt". If it is not given, the tool asks the researcher.
                               ".txt" is added when the name has no extension.
    directory (str, optional): the folder to save in, e.g. "C:/Users/me/Documents". If it is not given,
                               the file is saved in the folder the program was started from.
                               A folder that does not exist yet is made.

Output (str): what to tell the researcher, e.g. "I saved your summary to C:/.../snow_summary.txt".

No LLM is used here: saving a file is plain Python.
Test it (from the project folder): python3 -m llm.tools.export
"""
from pathlib import Path

DEFAULT_NAME = "summary.txt"


def export_summary(summary, file_name=None, directory=None):
    # Step 1: get a file name. Ask the researcher if the chat message did not give one.
    # A name with no extension ("my_summary") gets ".txt", so the file opens in any text editor.
    # Step 2: work out the folder. No folder given -> the folder the program was started from.
    # Make the folder if it is not there yet (parents=True also makes any folders above it).
    # Step 3: save the file. utf-8 keeps letters such as "é" in authors' names readable.
    # Step 4: tell the researcher where it went.
    # TODO
    raise NotImplementedError


if __name__ == "__main__":
    print(export_summary("Snow adds noise to LiDAR (Park & Shim, 2026).\n\nReferences (APA)\nPark, J., & Shim, I. (2026). LIORNet. arXiv."))
