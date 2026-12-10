import os
import sys
import unittest
from unittest.mock import patch

try:
    from fastapi.testclient import TestClient
except (ImportError, RuntimeError):
    # Starlette raises RuntimeError instead of ImportError when its test client's HTTP library is missing.
    # The web interface has its own requirements (requirements-web.txt). Without them these tests
    # are skipped, so the rest of the test suite still runs on a machine set up only for main.py.
    raise unittest.SkipTest("fastapi is not installed")

import arxiv_api
import web_server


def make_paper(arxiv_id, title):
    return {"title": title, "abstract": "One. Two.", "numbered_abstract": "[S1] One.\n[S2] Two.",
            "link": f"http://arxiv.org/abs/{arxiv_id}", "doi": f"10.48550/arXiv.{arxiv_id}",
            "arxiv_id": arxiv_id, "authors": ["Jane Doe"], "year": "2020",
            "fits": True, "reason": "It covers every part of your question: snow.", "strengths": [1.0]}


def fake_state(request):
    return {"spoken": request["question"], "question": "How do cars see in snow?",
            "entries": request.get("papers") or [],
            "papers": [make_paper("2001.00001", "Seeing through snow"), make_paper("2001.00002", "LiDAR in snow")]}


SUMMARY_CHOICE = {"tool": "summary", "length": 150, "style": None, "file_name": None, "directory": None}


class WebServerTests(unittest.TestCase):
    def setUp(self):
        web_server.reset_session()
        self.client = TestClient(web_server.app)

    def research(self, **body):
        body.setdefault("question", "umm how do cars see in snow?")
        body.setdefault("papers", [])
        return self.client.post("/api/research", json=body)

    @patch("web_server.answer_request", side_effect=fake_state)
    def test_research_runs_answer_request_and_sets_chat_defaults(self, answer):
        response = self.research(question="umm snow?", papers=["1706.03762"])

        self.assertEqual(response.status_code, 200)
        answer.assert_called_once_with({"question": "umm snow?", "papers": ["1706.03762"]})
        session = response.json()["session"]
        self.assertEqual(session["length"], 150)
        self.assertEqual(session["style"], "APA")
        self.assertIsNone(session["summary"])
        self.assertEqual(session["thread"], [])
        self.assertEqual(session["papers"][0]["position"], 1)
        self.assertEqual(session["papers"][1]["title"], "LiDAR in snow")
        self.assertEqual(self.client.get("/api/session").json()["session"]["question"], "How do cars see in snow?")

    @patch("web_server.answer_request", side_effect=fake_state)
    def test_research_passes_mode_and_selection(self, answer):
        dois = ["10.48550/arXiv.2006.11239", "10.48550/arXiv.2112.10752"]
        response = self.research(mode="compare", selected_papers=dois)

        request = answer.call_args.args[0]
        self.assertEqual(request["mode"], "compare")
        self.assertEqual(request["selected_papers"], dois)
        self.assertEqual(response.json()["session"]["mode"], "compare")

    @patch("web_server.answer_request")
    def test_blank_question_is_422(self, answer):
        response = self.research(question="   ")

        self.assertEqual(response.status_code, 422)
        answer.assert_not_called()

    @patch("web_server.answer_request", side_effect=ValueError("the LLM gave no answer"))
    def test_value_error_is_422_with_cli_text(self, _):
        response = self.research()

        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()["detail"],
                         "Sorry, that did not work. Please try again. the LLM gave no answer")

    @patch("web_server.answer_request", side_effect=arxiv_api.ArxivAPIError("HTTP 429"))
    def test_connection_error_is_502_with_cli_text(self, _):
        response = self.research()

        self.assertEqual(response.status_code, 502)
        self.assertEqual(response.json()["detail"], "Sorry, arXiv or Ollama could not be reached. HTTP 429")

    def test_other_error_is_500_with_type_and_clears_session(self):
        with patch("web_server.answer_request", side_effect=fake_state):
            self.research()
        with patch("web_server.answer_request", side_effect=RuntimeError("boom")):
            response = self.research()

        self.assertEqual(response.status_code, 500)
        self.assertEqual(response.json()["detail"], "RuntimeError: boom")
        self.assertIsNone(self.client.get("/api/session").json()["session"])

    def test_chat_without_session_is_409(self):
        response = self.client.post("/api/chat", json={"message": "summarize"})

        self.assertEqual(response.status_code, 409)

    @patch("web_server.run_tool", return_value="A summary [1].")
    @patch("web_server.route")
    @patch("web_server.answer_request", side_effect=fake_state)
    def test_chat_free_text_uses_router(self, answer, route, run_tool):
        # The history list keeps growing after each call, so the router's view of it is copied at call time.
        seen = []
        route.side_effect = lambda message, history, length: seen.append((message, list(history), length)) \
            or SUMMARY_CHOICE
        self.research()
        first = self.client.post("/api/chat", json={"message": "summarize the papers"})
        self.client.post("/api/chat", json={"message": "make it shorter"})

        self.assertEqual(first.status_code, 200)
        self.assertEqual(first.json()["reply"], "A summary [1].")
        self.assertEqual(first.json()["tool"], "summary")
        choice, message, state, research = run_tool.call_args_list[0].args
        self.assertEqual(choice, SUMMARY_CHOICE)
        self.assertEqual(message, "summarize the papers")
        self.assertEqual(state["question"], "How do cars see in snow?")
        self.assertIs(research, answer)
        # The router gets the chat so far, as in llm/chat.py.
        self.assertEqual(seen[0], ("summarize the papers", [], 150))
        self.assertEqual(seen[1][1], [
            {"role": "user", "content": "summarize the papers"},
            {"role": "assistant", "content": "A summary [1]."}])
        thread = first.json()["session"]["thread"]
        self.assertEqual([turn["role"] for turn in thread], ["user", "litscout"])
        self.assertEqual(thread[1]["text"], "A summary [1].")

    @patch("web_server.run_tool", return_value="(Doe et al.)")
    @patch("web_server.route")
    @patch("web_server.answer_request", side_effect=fake_state)
    def test_chat_button_builds_choice_without_router(self, _, route, run_tool):
        self.research()
        response = self.client.post("/api/chat", json={"message": "use MLA", "tool": "citations", "style": "MLA"})

        self.assertEqual(response.status_code, 200)
        route.assert_not_called()
        self.assertEqual(run_tool.call_args.args[0], {"tool": "citations", "length": 150, "style": "MLA",
                                                      "file_name": None, "directory": None})

    @patch("web_server.answer_request", side_effect=fake_state)
    def test_unknown_tool_or_style_is_422(self, _):
        self.research()

        self.assertEqual(self.client.post("/api/chat", json={"message": "x", "tool": "delete"}).status_code, 422)
        self.assertEqual(self.client.post("/api/chat", json={"message": "x", "tool": "citations",
                                                             "style": "IEEE"}).status_code, 422)

    @patch("web_server.answer_request", side_effect=fake_state)
    def test_busy_returns_409(self, answer):
        web_server.LOCK.acquire()
        try:
            response = self.research()
            busy = self.client.get("/api/session").json()["busy"]
        finally:
            web_server.LOCK.release()

        self.assertEqual(response.status_code, 409)
        self.assertTrue(busy)
        answer.assert_not_called()

    @patch("web_server.run_tool", return_value="Sorry, that did not work. Please try again. (no answer)")
    @patch("web_server.answer_request", side_effect=fake_state)
    def test_failed_rephrase_keeps_compare_mode(self, _, run_tool):
        self.research(mode="compare", selected_papers=["10.48550/arXiv.2001.00001"])
        response = self.client.post("/api/chat", json={"message": "what about rain", "tool": "rephrase"})

        # run_tool leaves the session as it was when the new search fails, so the old results stay a compare run.
        self.assertEqual(response.json()["session"]["mode"], "compare")

    @patch("web_server.answer_request", side_effect=fake_state)
    def test_successful_rephrase_clears_compare_mode(self, _):
        def new_search(choice, message, state, research):
            state.update(fake_state({"question": state["spoken"] + " or rain", "papers": []}))
            return "I searched again with the new question"

        self.research(mode="compare", selected_papers=["10.48550/arXiv.2001.00001"])
        with patch("web_server.run_tool", side_effect=new_search):
            response = self.client.post("/api/chat", json={"message": "what about rain", "tool": "rephrase"})

        self.assertIsNone(response.json()["session"]["mode"])

    def test_chat_while_a_search_runs_says_busy(self):
        web_server.LOCK.acquire()
        try:
            response = self.client.post("/api/chat", json={"message": "summarize"})
        finally:
            web_server.LOCK.release()

        self.assertEqual(response.status_code, 409)
        self.assertIn("still working", response.json()["detail"])

    def test_server_start_reads_input_from_devnull(self):
        original = sys.stdin
        try:
            # Entering the client runs the app's startup, as uvicorn does with either way of starting it.
            with TestClient(web_server.app):
                self.assertEqual(sys.stdin.name, os.devnull)
        finally:
            sys.stdin = original

    @patch("web_server.run_tool", return_value="I saved your summary to /tmp/snow.txt")
    @patch("web_server.answer_request", side_effect=fake_state)
    def test_export_button_passes_the_file_name(self, _, run_tool):
        self.research()
        response = self.client.post("/api/chat", json={"message": "export the summary as snow.txt", "tool": "export",
                                                       "file_name": "snow.txt"})

        self.assertEqual(response.status_code, 200)
        choice = run_tool.call_args.args[0]
        self.assertEqual(choice["file_name"], "snow.txt")
        # Exports from the page go to one known folder, whatever folder the server was started from.
        self.assertEqual(choice["directory"], str(web_server.EXPORT_FOLDER))
        # The Save button is the researcher's choice to export, so the tool does not ask in the terminal.
        self.assertTrue(choice["confirmed"])

    @patch("web_server.run_tool")
    @patch("web_server.answer_request", side_effect=fake_state)
    def test_file_name_with_a_folder_is_422(self, _, run_tool):
        self.research()
        for name in ["../snow.txt", "notes/snow.txt", "C:\\snow.txt", ".hidden", "a" * 101]:
            response = self.client.post("/api/chat", json={"message": "export", "tool": "export", "file_name": name})
            self.assertEqual(response.status_code, 422, name)
        run_tool.assert_not_called()

    @patch("web_server.answer_request", side_effect=fake_state)
    def test_clearing_the_session_forgets_the_research(self, _):
        self.research()
        response = self.client.delete("/api/session")

        self.assertEqual(response.status_code, 200)
        self.assertIsNone(self.client.get("/api/session").json()["session"])
        self.assertEqual(self.client.post("/api/chat", json={"message": "summarize"}).status_code, 409)

    def test_clearing_while_busy_is_409(self):
        web_server.LOCK.acquire()
        try:
            response = self.client.delete("/api/session")
        finally:
            web_server.LOCK.release()

        self.assertEqual(response.status_code, 409)

    @patch("web_server.answer_request")
    def test_session_passes_on_what_answer_request_returns(self, answer):
        state = fake_state({"question": "umm snow?", "papers": []})
        state["reports"] = [{"given": "10.48550/arXiv.2101.99999", "status": "broken", "note": "No paper exists.",
                             "title": None, "link": None, "position": None, "reason": None}]
        state["arxiv_complete"] = False
        state["analysis"] = {"mode": "compare", "heading": None, "text": None, "error": "Needs two papers."}
        state["papers"][0]["description"] = {"explanation": "Plain words.", "quote": "One.", "key_points": None,
                                             "details": None}
        answer.return_value = state

        session = self.research().json()["session"]

        self.assertEqual(session["reports"], state["reports"])
        self.assertFalse(session["arxiv_complete"])
        self.assertEqual(session["analysis"]["error"], "Needs two papers.")
        self.assertEqual(session["papers"][0]["description"]["explanation"], "Plain words.")

    @patch("web_server.run_tool", return_value="Compared papers:\nP1 = ranked paper 1: A")
    @patch("web_server.route")
    @patch("web_server.answer_request", side_effect=fake_state)
    def test_compare_button_uses_the_chat_follow_up_tool(self, _, route, run_tool):
        self.research()
        response = self.client.post("/api/chat", json={"message": "compare papers 1 and 2", "tool": "follow_up"})

        self.assertEqual(response.status_code, 200)
        route.assert_not_called()
        choice, message = run_tool.call_args.args[:2]
        self.assertEqual(choice["tool"], "follow_up")
        self.assertEqual(message, "compare papers 1 and 2")

    @patch("web_server.run_tool", return_value="Added as number 9: A paper")
    @patch("web_server.answer_request", side_effect=fake_state)
    def test_add_anyway_is_passed_to_the_add_doi_tool(self, _, run_tool):
        self.research()
        self.client.post("/api/chat", json={"message": "add 1706.03762", "tool": "add_doi"})
        self.assertFalse(run_tool.call_args.args[0]["add_anyway"])
        self.client.post("/api/chat", json={"message": "add 1706.03762", "tool": "add_doi", "add_anyway": True})
        self.assertTrue(run_tool.call_args.args[0]["add_anyway"])


if __name__ == "__main__":
    unittest.main()
