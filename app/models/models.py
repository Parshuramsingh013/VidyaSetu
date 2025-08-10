from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
 
class QuizGenerationRequest(BaseModel):
    source_type: str = Field(..., description="Type of source: 'youtube', 'prompt', 'context', 'text', or 'document'")
    source: str = Field(..., description="URL for youtube, prompt string, context/paragraph, text content, or file path for document")
    num_questions: int = Field(10, description="Number of questions to generate")
    difficulty: Optional[str] = Field("medium", description="Difficulty level of the quiz")
    previous_questions: Optional[List[str]] = Field([], description="A list of previously generated question texts to avoid repetition.")
    quiz_language: str = Field("english", description="Language for the quiz: 'english', 'hindi', or 'gujarati'")
    question_type: str = Field("mcq", description="Type of questions to generate: 'mcq', 'true_false', or 'fill_in_the_blanks'")
 
class Question(BaseModel):
    question_text: str
    options: List[str]
    correct_answer: str
    explanation: Optional[str] = None
    timestamp: Optional[str] = None
 
class VideoRecommendation(BaseModel):
    title: str
    video_id: str
    url: str
    thumbnail: str
 
class QuizResponse(BaseModel):
    title: Optional[str] = None
    questions: List[Question]
    summary: Optional[str] = None
    flashcards: Optional[List[Dict[str, str]]] = None
    recommendations: Optional[List[VideoRecommendation]] = None
 
class Flashcard(BaseModel):
    question: str
    answer: str
 
class RecommendationRequest(BaseModel):
    topic: str
    num_recommendations: int = 5
 
# class VideoRecommendation(BaseModel):
#     title: str
#     video_id: str
#     url: str
 
class RecommendationResponse(BaseModel):
    recommendations: List[VideoRecommendation]