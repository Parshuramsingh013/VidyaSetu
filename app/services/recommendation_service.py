from langchain_openai import ChatOpenAI
from langchain.prompts import ChatPromptTemplate
from langchain.schema import StrOutputParser
 
from app.core.config import settings
from app.services.youtube_service import get_video_recommendations
 
class RecommendationService:
    def __init__(self):
        self.llm = ChatOpenAI(api_key=settings.OPENAI_API_KEY, model="gpt-4.1")
 
    def get_llm_recommendations(self, topic: str, num_recommendations: int = 3):
        prompt = ChatPromptTemplate.from_template(
            """Given the topic '{topic}', what are some related topics or next steps for a learner?
            Provide a comma-separated list of 3-5 keywords or short phrases.
            For example, if the topic is 'Introduction to Python', you could suggest: 'Python data structures, Python functions, Object-oriented programming in Python'.
            """
        )
        chain = prompt | self.llm | StrOutputParser()
       
        recommended_topics_str = chain.invoke({"topic": topic})
        recommended_topics = [t.strip() for t in recommended_topics_str.split(',')]
 
        all_recommendations = []
        for rec_topic in recommended_topics:
            # Get 1-2 videos per recommended topic to get a variety
            video_recs = get_video_recommendations(rec_topic, num_recommendations=4)
            # Filter: Only keep videos whose title is study/educational related
            for video in video_recs:
                title = video["title"]
                # Use LLM to check if the title is study related
                check_prompt = ChatPromptTemplate.from_template(
                    """
                    You are an expert educational content classifier. Analyze the following video title and determine if it is strictly related to study, academics, or educational topics (such as science, math, history, language, etc). If it is, respond with a JSON: {\"is_study_related\": true}. If not, respond with a JSON: {\"is_study_related\": false, \"reason\": \"<brief reason>\"}.
                    Title:
                    {title}
                    """
                )
                chain = check_prompt | self.llm | StrOutputParser()
                result = chain.invoke({"title": title})
                import json as _json
                try:
                    result_json = _json.loads(result)
                    if result_json.get("is_study_related", False):
                        all_recommendations.append(video)
                except Exception:
                    # If LLM output is not valid JSON, skip this video
                    continue
                if len(all_recommendations) >= num_recommendations:
                    break
            if len(all_recommendations) >= num_recommendations:
                break
        return all_recommendations[:num_recommendations]