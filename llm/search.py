"""LS.5 Search: turns the research question into short search queries.

Function: build_queries(research_question)

Input:
    research_question (str): the question the review is about.
    Sample: "How do rain, fog and snow affect computer-vision systems for driving?"

Output (list of str): three to five queries. Each query is two to four words, and a paper matches the
    query only if it has every word. Use one weather word and one or two driving or vision words.
    Sample: ["fog driving camera", "snow lidar detection", "rain autonomous perception"]

Raises ValueError if the LLM's answer can't be used.
Test it: python3 llm/search.py      Score it: python3 score.py search
"""
import ollama

if __package__:
    from .utils import read_json
else:
    from utils import read_json

instruction = 'You are a research assistant who writes search queries for a database of academic papers. Read the research question and ' \
'find its key elements: the main topics a relevant paper must cover. Most questions have two or three key elements. Create a list of synonyms ' \
'for these for these key elements. Then write five search queries. Each query must contain exactly one word from the list of synonyms for ' \
'every key element, so a query has as many words as the question has key elements. Across the five queries, use different words for the same key' \
' element so that together they find papers that describe the same topic in different ways. Do not include filler words such as um, uh, umm, or' \
' "you know" in any search queries'

context = 'A paper is found by a query only if its title or abstract contains every word of that query, ' \
'so every extra or uncommon word causes papers to be missed. Choose each word the way researchers write ' \
'it in a paper abstract, not the name of the whole field: for example, use "perception", "detection" or ' \
'"image" instead of "computer vision", and "adolescent" or "teen" instead of "teenagers". ' \
'Use single words only, never a phrase such as "machine learning" or "social media". ' \
'If the question lists several examples of one key element, such as several weather conditions, ' \
'spread them across the queries so each example appears in at least one query. ' \
'Write every query in lowercase with no punctuation.'

examples = 'Question: "How do rain, fog and snow affect computer-vision systems for driving?" ' \
'Key elements: weather (rain, fog, snow), vision (detection, lidar, perception), driving (driving, autonomous) ' \
'Response:  ["fog detection driving", "snow lidar driving", "rain perception autonomous"] ' \
'Question: "What effect does social media use have on anxiety in teenagers?" ' \
'Key elements: social media (instagram, online, smartphone, facebook), anxiety (anxiety, stress, wellbeing), ' \
'teenagers (adolescent, teen, youth) ' \
'Response:  ["instagram anxiety adolescent", "online stress teen", ' \
'"smartphone anxiety youth", "facebook wellbeing adolescent"] ' \
'Question: "Can machine learning predict crop yields from satellite imagery?" ' \
'Key elements: machine learning (neural, learning, regression), crop yield (yield, wheat, maize), ' \
'satellite imagery (satellite, landsat, sentinel) ' \
'Response:  ["neural yield satellite", "learning wheat satellite", ' \
'"regression maize landsat", "learning yield sentinel"]'


output_format = 'The outputs should be in a JSON format with they only one key "queries".'



def build_prompt(research_question):
    prompt = f"""<instruction>{instruction}</instruction>
<context>{context}</context>
<examples>{examples}</examples>
<output_format>{output_format}</output_format>
<query>Question: {research_question}
Output:</query>"""
    return prompt


def build_queries(research_question):
    valid_query_list = False
    counter = 0
    while not valid_query_list:

        prompt = build_prompt(research_question)
        reply = ollama.generate(model="llama3.2", prompt=prompt, format="json", options={"num_predict": 500})
        response = reply.response
        query_list = read_json(response).get("queries", [])

        if len(query_list) >= 3: #checks length of list
            valid_query_list = True   #turns validation bool to true. loop turns back false if entry is empty or not a string

            for entry in query_list:
                if type(entry) != str or len(entry) == 0 or (entry.count(" ") >= 4 and entry.count(" ") >= 1):
                    valid_query_list = False

        if not valid_query_list:
            counter += 1

        if counter >= 3:
            raise ValueError

    return query_list


if __name__ == "__main__":
    question = input("Research question: ")
    print(build_queries(question))
