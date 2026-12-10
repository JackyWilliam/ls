"""LitScout in the browser: a thin HTTP layer over the code that main.py and the chat already use.

Run from the project folder (Ollama must be running, with the llama3.2 model):
    python3 web_server.py
then open http://127.0.0.1:8000. The page itself is built once with: cd web && npm install && npm run build

This file adds no research logic. A search calls main.answer_request, and a chat message goes through
llm.router.route and llm.chat.run_tool, exactly as in the command-line chat. When the existing code does
not return something, the page says so instead of this file filling it in (see web/DESIGN.md).
"""
import os
import re
import sys
import threading
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

import arxiv_api
from llm.chat import DEFAULT_LENGTH, run_tool
from llm.router import STYLES, route
from main import answer_request

# The chat tools a button may name directly; "follow_up" is the chat's compare / explain tool.
CHAT_TOOLS = ["rephrase", "follow_up", "summary", "add_doi", "citations", "export"]
# A file name only, as the router accepts one: export_summary saves it in the folder the server was started
# from, so a name with a folder in it (or "..") could write somewhere else.
FILE_NAME = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_. -]{0,99}$")
PAGE_FOLDER = Path(__file__).resolve().parent / "web" / "dist"
# Exports from the page always land here (ignored by git), whatever folder the server was started from.
EXPORT_FOLDER = Path(__file__).resolve().parent / "exports"



@asynccontextmanager
async def lifespan(_app):
    # No one types at the server: add_doi and export_summary ask with input(). Reading from an empty
    # input makes them take the way they already have for "no one is typing" instead of waiting forever.
    # This runs at startup, so it also holds when the server is started with `uvicorn web_server:app`.
    sys.stdin = open(os.devnull, encoding="utf-8")
    yield


app = FastAPI(title="LitScout", lifespan=lifespan)

# One researcher on one computer: the page works on one current research, like one run of main.py.
# SESSION is the same dict main.answer_request returns and the chat tools change, so the tools see
# exactly what they see in the command line.
SESSION = None
HISTORY = []    # the router's ollama.chat messages, as llm/chat.py keeps them
THREAD = []     # what the page shows of the chat: {role, text, tool, ok}
MODE = None     # "compare" or "synthesis" when the search was asked for one
# A search takes a minute or more and the chat tools change SESSION, so only one request runs at a time.
LOCK = threading.Lock()


class ResearchBody(BaseModel):
    question: str
    papers: list[str] = []
    mode: str | None = None
    selected_papers: list[str] | None = None


class ChatBody(BaseModel):
    message: str
    tool: str | None = None
    length: int | None = None
    style: str | None = None
    file_name: str | None = None
    add_anyway: bool = False


def reset_session():
    global SESSION, HISTORY, THREAD, MODE
    SESSION, HISTORY, THREAD, MODE = None, [], [], None


def paper_json(position, paper):
    return {**paper, "position": position}


def session_json():
    if SESSION is None:
        return None
    return {
        "spoken": SESSION["spoken"],
        "question": SESSION["question"],
        "entries": SESSION["entries"],
        "papers": [paper_json(position, paper) for position, paper in enumerate(SESSION["papers"], start=1)],
        "summary": SESSION.get("summary"),
        "length": SESSION.get("length"),
        "style": SESSION.get("style"),
        # What main.answer_request now returns besides the papers. .get, because a session made before that
        # change, or by a tool that rebuilds it, may not have them.
        "reports": SESSION.get("reports", []),
        "arxiv_complete": SESSION.get("arxiv_complete", True),
        "analysis": SESSION.get("analysis"),
        "mode": MODE,
        "thread": THREAD,
    }


def fail(error):
    """Turns an error into the answer main.main() would print, with a matching HTTP status."""
    if isinstance(error, HTTPException):
        return error
    if isinstance(error, (ConnectionError, arxiv_api.ArxivAPIError)):
        return HTTPException(502, f"Sorry, arXiv or Ollama could not be reached. {error}")
    if isinstance(error, ValueError):
        return HTTPException(422, f"Sorry, that did not work. Please try again. {error}")
    # main.py does not catch anything else: the command line would stop with a traceback.
    # The page shows the error as it is, so the team can see what broke.
    return HTTPException(500, f"{type(error).__name__}: {error}")


def take_lock():
    if not LOCK.acquire(blocking=False):
        raise HTTPException(409, "LitScout is still working on the last request. Please wait for it to finish.")


@app.get("/api/session")
def get_session():
    return {"busy": LOCK.locked(), "session": session_json()}


@app.delete("/api/session")
def clear_session():
    # "New research" ends the current one for good: LitScout keeps no history, as the command line keeps none
    # once its chat ends. Clearing it here also stops a page reload from bringing it back.
    take_lock()
    try:
        reset_session()
        return {"busy": False, "session": None}
    finally:
        LOCK.release()


@app.post("/api/research")
def research(body: ResearchBody):
    global SESSION, MODE
    question = body.question.strip()
    if not question:
        raise HTTPException(422, "Please type a research question.")
    take_lock()
    try:
        # The page is about one current research: a new search replaces the old one from the start,
        # so a search that fails leaves no old results that look like its answer.
        reset_session()
        request = {"question": question, "papers": body.papers}
        if body.mode:
            request["mode"] = body.mode
        if body.selected_papers is not None:
            request["selected_papers"] = body.selected_papers
        try:
            state = answer_request(request)
        except Exception as error:
            raise fail(error)
        # The defaults start_chat sets before its loop: no summary yet, 150 words, APA.
        state["summary"] = None
        state["length"] = DEFAULT_LENGTH
        state["style"] = "APA"
        SESSION = state
        MODE = body.mode
        return {"busy": False, "session": session_json()}
    finally:
        LOCK.release()


@app.post("/api/chat")
def chat(body: ChatBody):
    global MODE
    message = body.message.strip()
    if not message:
        raise HTTPException(422, "Please type a message.")
    if body.tool is not None and body.tool not in CHAT_TOOLS:
        raise HTTPException(422, f"Unknown tool: {body.tool}")
    if body.style is not None and body.style not in STYLES:
        raise HTTPException(422, f"Unknown citation style: {body.style}")
    if body.length is not None and not 20 <= body.length <= 2000:
        raise HTTPException(422, "The summary length must be between 20 and 2000 words.")
    if body.file_name is not None and not FILE_NAME.match(body.file_name):
        raise HTTPException(422, "Use a plain file name such as snow_summary.txt, without a folder.")
    # The lock comes first: while a search runs the session is empty, and the answer should be "busy".
    take_lock()
    try:
        if SESSION is None:
            raise HTTPException(409, "Ask a research question first.")
        spoken_before = SESSION["spoken"]
        try:
            if body.tool:
                # A button already says which tool it means, so the router is not asked. The choice has
                # the same shape the router returns; never a folder, so export saves where the CLI would.
                choice = {"tool": body.tool, "length": body.length or SESSION["length"], "style": body.style,
                          "file_name": body.file_name, "directory": None}
                if body.tool == "add_doi":
                    # Not None: the page asks "add it anyway?" itself, so add_doi must not wait for input().
                    choice["add_anyway"] = body.add_anyway
                if body.tool == "export":
                    # The Save button is the researcher's choice to export, so export_summary does not ask.
                    choice["directory"] = str(EXPORT_FOLDER)
                    choice["confirmed"] = True
            else:
                choice = route(message, HISTORY, SESSION["length"])
            reply = run_tool(choice, message, SESSION, answer_request)
        except Exception as error:
            raise fail(error)
        if SESSION["spoken"] != spoken_before:
            # rephrase ran a new, plain search: a comparison asked for earlier no longer applies to it.
            # When its search fails, run_tool answers with an error and leaves the old session as it was.
            MODE = None
        # Every turn goes into the history, also a button's, so "make it shorter" still has its context.
        HISTORY.append({"role": "user", "content": message})
        HISTORY.append({"role": "assistant", "content": reply})
        THREAD.append({"role": "user", "text": message, "tool": choice["tool"], "ok": True})
        THREAD.append({"role": "litscout", "text": reply, "tool": choice["tool"], "ok": True})
        return {"reply": reply, "tool": choice["tool"], "session": session_json()}
    finally:
        LOCK.release()


if PAGE_FOLDER.is_dir():
    # Mounted last, so the /api routes above are matched first.
    app.mount("/", StaticFiles(directory=PAGE_FOLDER, html=True), name="page")


def main():
    import uvicorn

    # Titles on arXiv have letters and symbols that a Windows terminal can't always print (as in main.py).
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if not PAGE_FOLDER.is_dir():
        print("The page is not built yet: run  cd web && npm install && npm run build", flush=True)
    print("LitScout is running at http://127.0.0.1:8000", flush=True)
    uvicorn.run(app, host="127.0.0.1", port=8000)


if __name__ == "__main__":
    main()
