from langchain_openai import ChatOpenAI
from langchain.prompts import ChatPromptTemplate
from langchain.schema import StrOutputParser
from langgraph.graph import StateGraph, END
from typing import TypedDict, List
import json
 
from app.core.config import settings
from app.services.youtube_service import get_youtube_transcript, format_transcript_with_timestamps
 
# Define the state for our LangGraph
class GraphState(TypedDict):
    source_type: str
    source_text: str
    num_questions: int
    difficulty: str
    generated_questions: List[str]
    quiz_json: str
    quiz_language: str
    question_type: str
 
class QuizGenerationService:
    from typing import Tuple
    def _is_study_related(self, source_text: str, quiz_language: str) -> Tuple[bool, str]:
        """
        Uses the LLM to determine if the provided text is study/educational related.
        Returns (True, None) if study related, (False, reason) otherwise.
        """
        check_prompt = ChatPromptTemplate.from_template(
            """
            You are an expert educational content classifier. Analyze the following text and determine if it is strictly related to study, academics, or educational topics (such as science, math, history, language, etc). If it is, respond with a JSON: {{"is_study_related": true}}. If not, respond with a JSON: {{"is_study_related": false, "reason": "<brief reason>"}}.
            Text:
            {source_text}
            """
        )
        chain = check_prompt | self.llm | StrOutputParser()
        result = chain.invoke({"source_text": source_text})
        try:
            result_json = json.loads(result)
            return result_json.get("is_study_related", False), result_json.get("reason", "Not study related.")
        except Exception:
            return False, "Could not determine if content is study related."
    def __init__(self):
        self.llm = ChatOpenAI(api_key=settings.OPENAI_API_KEY, model="gpt-4.1")
        self.graph = self._build_graph()
 
    def _build_graph(self):
        graph = StateGraph(GraphState)
        graph.add_node("generate_questions", self._generate_questions_node)
        graph.add_node("format_quiz", self._format_quiz_node)
 
        graph.set_entry_point("generate_questions")
        graph.add_edge("generate_questions", "format_quiz")
        graph.add_edge("format_quiz", END)
 
        return graph.compile()
 
    def _generate_questions_node(self, state: GraphState):
        # Validate if the content is study related before generating quiz
        is_study, reason = self._is_study_related(state["source_text"], state["quiz_language"])
        if not is_study:
            # Return a quiz_json with required fields (empty), plus error info, for Pydantic validation
            error_response = {
                "summary": None,
                "questions": [],
                "flashcards": [],
                "error": "The provided content does not appear to be study or educational related. Please provide a relevant educational prompt or video.",
                "reason": reason,
                "error_code": 229
            }
            return {"generated_questions": state["generated_questions"], "quiz_json": json.dumps(error_response)}
 
        if state["source_type"] == "prompt":
            prompt = ChatPromptTemplate.from_template(
                """
                You are a helpful assistant designed to create educational materials.
                The user has selected the quiz language: {quiz_language}. Generate all output in this language.
                The user wants to generate questions of type: {question_type}.
 
                Treat the following text as a topic or prompt. Generate a set of {num_questions} questions of {difficulty} difficulty and of type {question_type} based on this topic. Do not use timestamps in your output. For each question:
                    - If type is 'mcq', provide the question text, a list of 4 options, the correct answer, and an explanation.
                    - If type is 'true_false', provide the question text, two options: 'True' and 'False', the correct answer (either 'True' or 'False'), and an explanation.
                    - If the type is 'fill_in_the_blanks':
                        • Write a complete, grammatically correct sentence with **EXACTLY ONE blank**, indicated by FOUR underscores: `____`.
                        • The blank MUST appear naturally **inside the sentence** (not at the start or end).
                        • Example: *"Prompt engineering helps models generate ____ output."*
                        • The sentence MUST make sense when read aloud, with the blank naturally fitting where the missing word should be.
                        • Do NOT include the answer in the sentence — only in the options.
                        • Provide exactly 4 options, the correct answer, and an explanation.
                Also provide a brief summary of the topic (2-3 sentences) and a list of {num_questions} flashcards, each with a question and a concise answer.
 
                Avoid generating questions you have already generated: {generated_questions}
 
                Text:
                {source_text}
 
                Provide the entire output as a single JSON object with the keys: 'summary', 'questions', and 'flashcards'.
                The 'questions' key should be a list of objects, each with 'question_text', 'options', 'correct_answer', 'explanation'.
                The 'flashcards' key should be a list of objects, each with 'question' and 'answer'.
                """
            )
        elif state["source_type"] == "youtube":
            prompt = ChatPromptTemplate.from_template(
                """
                You are a helpful assistant designed to create educational materials.
                The user has selected the quiz language: {quiz_language}. Generate all output in this language.
                The user wants to generate questions of type: {question_type}.
 
                Use the following text (with timestamps) as the source. Generate a comprehensive JSON output that includes:
                1.  A brief summary of the text (about 2-3 sentences).
                2.  A list of {num_questions} questions of {difficulty} difficulty and of type {question_type}.
                3.  For each question:
                    - If type is 'mcq', provide the question text, a list of 4 options, the correct answer, an explanation, and the starting timestamp from the text where the answer is discussed (if available).
                    - If type is 'true_false', provide the question text, two options: 'True' and 'False', the correct answer (either 'True' or 'False'), an explanation, and the starting timestamp from the text where the answer is discussed (if available).
                    - If the type is 'fill_in_the_blanks':
                        • Write a complete, grammatically correct sentence with **EXACTLY ONE blank**, indicated by FOUR underscores: `____`.
                        • The blank MUST appear naturally **inside the sentence** (not at the start or end).
                        • Example: *"Prompt engineering helps models generate ____ output."*
                        • The sentence MUST make sense when read aloud, with the blank naturally fitting where the missing word should be.
                        • Do NOT include the answer in the sentence — only in the options.
                        • Provide exactly 4 options, the correct answer, an explanation, and the timestamp (as a string, e.g., "52.1").
                4.  A list of {num_questions} flashcards, each with a question and a concise answer.
 
                Avoid generating questions you have already generated: {generated_questions}
 
                Text with Timestamps:
                {source_text}
 
                Provide the entire output as a single JSON object with the keys: 'summary', 'questions', and 'flashcards'.
                The 'questions' key should be a list of objects, each with 'question_text', 'options', 'correct_answer', 'explanation', and 'timestamp' (the timestamp MUST be a string, e.g., "4.8").
                The 'flashcards' key should be a list of objects, each with 'question' and 'answer'.
                """
            )
        else:
            raise ValueError("Unsupported source_type for quiz generation.")
 
        chain = prompt | self.llm | StrOutputParser()
        generated_json = chain.invoke(state)
        updated_generated_questions = state['generated_questions']
        return {"generated_questions": updated_generated_questions, "quiz_json": generated_json}
 
    def _format_quiz_node(self, state: GraphState):
        # The output from the LLM should already be in JSON format.
        # Here you could add validation or further formatting if needed.
        return {"quiz_json": state["quiz_json"]}
 
    def generate_quiz(self, source_type: str, source: str, num_questions: int, difficulty: str, previous_questions: List[str], quiz_language: str, question_type: str):
        allowed_languages = ['english', 'hindi', 'gujarati']
        detected_language = None
        source_text = None
        recommendations = None
        input_video_info = None
        if source_type == 'youtube':
            try:
                transcript, detected_language = get_youtube_transcript(source)
            except Exception as e:
                # If the error is about video duration, return null quiz response with status_code 403 and no recommendations
                if 'duration exceeds 10 minutes' in str(e).lower():
                    from fastapi import status
                    error_response = {
                        "summary": None,
                        "questions": [],
                        "flashcards": [],
                        "error": "The provided YouTube video is longer than 10 minutes. Please provide a shorter video.",
                        "reason": str(e),
                        "error_code": 403,
                        "status_code": status.HTTP_403_FORBIDDEN,
                        "recommendations": None
                    }
                    return error_response
                else:
                    raise
            if detected_language.lower() not in allowed_languages:
                raise ValueError(f"Only English, Hindi, and Gujarati videos are supported. Detected: {detected_language}")
            source_text = format_transcript_with_timestamps(transcript)
 
            # --- Extract keywords/phrases from transcript using LLM ---
            keyword_prompt = ChatPromptTemplate.from_template(
                """
                Extract 7 to 10 important keywords or short phrases (max 3 words each) that best represent the main topics or concepts from the following transcript. Return them as a comma-separated list, no numbering, no extra text.
                Transcript:
                {transcript}
                """
            )
            chain = keyword_prompt | self.llm | StrOutputParser()
            keywords_str = chain.invoke({"transcript": " ".join([entry['text'] for entry in transcript])})
            keywords = [k.strip() for k in keywords_str.split(',') if k.strip()]
            # Add 'long video' at the start if not present, and ensure 10 keywords
            if 'long video' not in [k.lower() for k in keywords]:
                keywords = ['long video'] + keywords
            keywords = keywords[:10]
            # After extracting keywords
            if not keywords or all(k.lower() == 'long video' for k in keywords):
                # Fallback: use video title or a default keyword
                if input_video_info and input_video_info.get('title'):
                    keywords = [input_video_info['title']]
                else:
                    keywords = ['education']
            keyword_query = ", ".join(keywords)
            # --- Get input video details ---
            from googleapiclient.discovery import build
            import re
            youtube_api = build('youtube', 'v3', developerKey=settings.YOUTUBE_API_KEY)
            match = re.search(r"v=([\w-]+)", source)
            video_id = match.group(1) if match else None
            if video_id:
                video_response = youtube_api.videos().list(
                    part="snippet",
                    id=video_id
                ).execute()
                items = video_response.get("items", [])
                if items:
                    snippet = items[0]["snippet"]
                    input_video_info = {
                        "title": snippet["title"],
                        "video_id": video_id,
                        "url": f"https://www.youtube.com/watch?v={video_id}",
                        "thumbnail": snippet["thumbnails"]["high"]["url"] if "high" in snippet["thumbnails"] else snippet["thumbnails"]["default"]["url"]
                    }
            # --- Get video recommendations ---
            from app.services.youtube_service import get_video_recommendations
            recommendations = get_video_recommendations(keyword_query, num_recommendations=5)
        elif source_type == 'text' or source_type == 'prompt':
            source_text = source
        elif source_type == 'document':
            with open(source, 'r') as f:
                source_text = f.read()
        else:
            raise ValueError("Unsupported source type")
 
        if quiz_language.lower() not in allowed_languages:
            raise ValueError("Quiz language must be English, Hindi, or Gujarati.")
 
        allowed_types = ['mcq', 'true_false', 'fill_in_the_blanks']
        if question_type not in allowed_types:
            raise ValueError("Question type must be one of: 'mcq', 'true_false', 'fill_in_the_blanks'.")
 
        initial_state = {
            "source_type": source_type,
            "source_text": source_text,
            "num_questions": num_questions,
            "difficulty": difficulty,
            "generated_questions": previous_questions,
            "quiz_language": quiz_language,
            "question_type": question_type,
        }
 
        final_state = self.graph.invoke(initial_state)
        quiz_json = json.loads(final_state['quiz_json'])
        # For YouTube source, add title at the top level and recommendations as before
        if source_type == 'youtube':
            if input_video_info:
                quiz_json['title'] = input_video_info['title']
            # Always include recommendations (empty list if none), but only if quiz was generated (not for error/null quiz)
            if quiz_json.get('summary') is not None:
                quiz_json['recommendations'] = recommendations if recommendations else []
        return quiz_json