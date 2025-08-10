from fastapi import Body, APIRouter, HTTPException
from app.models.models import (
    QuizGenerationRequest,
    QuizResponse,
    RecommendationRequest,
    RecommendationResponse
)
from app.services.quiz_service import QuizGenerationService
from app.services.recommendation_service import RecommendationService
 
router = APIRouter()
quiz_service = QuizGenerationService()
recommendation_service = RecommendationService()
@router.post("/generate_quiz_from_prompt", response_model=QuizResponse)
async def generate_quiz_from_prompt(
    prompt: str = Body(..., embed=True),
    num_questions: int = Body(5),
    difficulty: str = Body("medium"),
    quiz_language: str = Body("english"),
):
    try:
        quiz_data = quiz_service.generate_quiz_from_prompt(
            prompt=prompt,
            num_questions=num_questions,
            difficulty=difficulty,
            quiz_language=quiz_language,
        )
        return QuizResponse(**quiz_data)
    except Exception as e:
        if str(e) == "The provided prompt does not appear to be study or educational related. Please provide a relevant educational prompt.":
            raise HTTPException(status_code=229, detail=str(e))
        raise HTTPException(status_code=500, detail=str(e))
 
@router.post("/generate_quiz_from_paragraph", response_model=QuizResponse)
async def generate_quiz_from_paragraph(
    paragraph: str = Body(..., embed=True),
    num_questions: int = Body(5),
    difficulty: str = Body("medium"),
    quiz_language: str = Body("english"),
):
    try:
        quiz_data = quiz_service.generate_quiz_from_paragraph(
            paragraph=paragraph,
            num_questions=num_questions,
            difficulty=difficulty,
            quiz_language=quiz_language,
        )
        return QuizResponse(**quiz_data)
    except Exception as e:
        if str(e) == "The provided paragraph does not appear to be study or educational related. Please provide a relevant educational paragraph.":
            raise HTTPException(status_code=229, detail=str(e))
        raise HTTPException(status_code=500, detail=str(e))
 
from fastapi import APIRouter, HTTPException
from app.models.models import (
    QuizGenerationRequest,
    QuizResponse,
    RecommendationRequest,
    RecommendationResponse
)
from app.services.quiz_service import QuizGenerationService
from app.services.recommendation_service import RecommendationService
 
router = APIRouter()
quiz_service = QuizGenerationService()
recommendation_service = RecommendationService()
 
@router.post("/generate_quiz", response_model=QuizResponse)
async def generate_quiz(request: QuizGenerationRequest):
    try:
        quiz_data = quiz_service.generate_quiz(
            source_type=request.source_type,
            source=request.source,
            num_questions=request.num_questions,
            difficulty=request.difficulty,
            previous_questions=request.previous_questions,
            quiz_language=request.quiz_language,
            question_type=request.question_type,
        )
        return QuizResponse(**quiz_data)
    except Exception as e:
        # Custom error code for irrelevant YouTube content
        if str(e) == "The provided YouTube video does not appear to be study or educational related. Please provide a relevant educational video.":
            raise HTTPException(status_code=229, detail=str(e))
        raise HTTPException(status_code=500, detail=str(e))
 
@router.post("/recommendations", response_model=RecommendationResponse)
async def recommendations(request: RecommendationRequest):
    try:
        recommendations = recommendation_service.get_llm_recommendations(
            topic=request.topic,
            num_recommendations=request.num_recommendations
        )
        return RecommendationResponse(recommendations=recommendations)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))