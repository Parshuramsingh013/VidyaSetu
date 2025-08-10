from youtube_transcript_api import YouTubeTranscriptApi
from app.core.config import settings
from googleapiclient.discovery import build
from pytube import YouTube
 
def get_video_duration_seconds(youtube_url: str) -> int:
    """
    Returns the duration of the YouTube video in seconds.
    """
    # Normalize the URL to ensure it's a direct video link for pytube
    import re
    video_id = None
    # Try to extract the 11-character video ID from the URL
    id_match = re.search(r"(?:v=|youtu.be/|embed/)([\w-]{11})", youtube_url)
    if id_match:
        video_id = id_match.group(1)
    else:
        # fallback: try to find any 11-char string (not perfect, but better than fail)
        generic_id = re.findall(r"[\w-]{11}", youtube_url)
        if generic_id:
            video_id = generic_id[0]
    if not video_id:
        raise ValueError("Could not extract video ID from the provided URL for duration check.")
 
    # Try pytube, but if it fails, fallback to YouTube Data API
    normalized_url = f"https://www.youtube.com/watch?v={video_id}"
    try:
        yt = YouTube(normalized_url)
        return yt.length  # in seconds
    except Exception:
        # Fallback: Use YouTube Data API v3
        from app.core.config import settings
        from googleapiclient.discovery import build
        youtube = build('youtube', 'v3', developerKey=settings.YOUTUBE_API_KEY)
        request = youtube.videos().list(
            part="contentDetails",
            id=video_id
        )
        response = request.execute()
        items = response.get("items", [])
        if not items:
            raise ValueError("Could not fetch video details from YouTube API.")
        duration_str = items[0]["contentDetails"]["duration"]  # e.g., 'PT9M30S'
        # Parse ISO 8601 duration
        import isodate
        duration_sec = int(isodate.parse_duration(duration_str).total_seconds())
        return duration_sec
 
def get_youtube_transcript(video_url: str):
    from langdetect import detect
    # Validate video duration (should not exceed 10 minutes = 600 seconds)
    try:
        duration = get_video_duration_seconds(video_url)
    except Exception as e:
        raise ValueError(f"Could not fetch video duration. Please check the YouTube URL. Details: {e}")
    if duration > 600:
        raise ValueError("Video duration exceeds 10 minutes. Please provide a shorter video.")
 
    # Robust video ID extraction
    import re
    match = re.search(r"(?:v=|youtu.be/|embed/)([\w-]{11})", video_url)
    if match:
        video_id = match.group(1)
    else:
        raise ValueError("Could not extract video ID from the provided URL.")
 
    try:
        transcript = YouTubeTranscriptApi.get_transcript(video_id)
    except Exception as e:
        raise ValueError(f"Could not fetch transcript for video ID {video_id}. Details: {e}")
    # Concatenate transcript text for language detection
    full_text = " ".join([entry['text'] for entry in transcript])
    try:
        detected_lang = detect(full_text)
    except Exception as e:
        raise ValueError(f"Could not detect language from transcript. Details: {e}")
    # Map langdetect codes to language names
    lang_map = {'en': 'english', 'hi': 'hindi', 'gu': 'gujarati'}
    language = lang_map.get(detected_lang, detected_lang)
    return transcript, language
 
def format_transcript_with_timestamps(transcript: list):
    formatted_transcript = ""
    for entry in transcript:
        start_time = entry['start']
        text = entry['text']
        formatted_transcript += f"[{start_time}] {text}\n"
    return formatted_transcript
 
def get_video_recommendations(topic: str, num_recommendations: int = 5):
    import re
    youtube = build('youtube', 'v3', developerKey=settings.YOUTUBE_API_KEY)
    try:
        # Try both "{topic} tutorial" and just "{topic}" for broader results
        queries = [f"{topic} tutorial", f"{topic}"]
        seen_ids = set()
        recommendations = []
        forbidden_keywords = [
            "fenfest", "fest", "body language", "fashion", "dance", "music", "college", "event", "celebration", "party", "vlog", "funny", "comedy", "roast", "prank", "shorts", "motivation", "influencer", "lifestyle", "reaction", "trailer", "movie", "film", "song", "cover", "official", "live", "performance", "award", "ceremony", "talent", "audition", "contest", "winner", "model", "actor", "actress", "beauty", "makeup", "grooming", "mr.", "miss", "mrs.", "king", "queen", "prince", "princess", "bodybuilding", "gym", "workout", "fitness", "crush", "love", "relationship", "couple", "dating", "marriage", "wedding", "anniversary", "birthday", "farewell", "freshers", "farewell", "alumni", "reunion", "farewell", "farewell party", "freshers party", "annual day", "cultural", "fashion show", "talent show", "body language perfect"
        ]
        college_pattern = re.compile(r"\\bcollege\\b|\\binstitute\\b|\\buniversity\\b|\\bacademy\\b|\\bschool\\b")
        for q in queries:
            request = youtube.search().list(
                q=q,
                part="snippet",
                type="video",
                maxResults=30
            )
            response = request.execute()
            for item in response.get("items", []):
                video_id = item["id"]["videoId"]
                title = item["snippet"]["title"].lower()
                description = item["snippet"].get("description", "").lower()
                if any(kw in title or kw in description for kw in forbidden_keywords):
                    continue
                if college_pattern.search(title) or college_pattern.search(description):
                    continue
                if len(title) < 8 or title in ["introduction", "lecture", "session", "class", "tutorial", "lesson"]:
                    continue
                if video_id in seen_ids:
                    continue
                seen_ids.add(video_id)
                recommendations.append({
                    "title": item["snippet"]["title"],
                    "video_id": video_id,
                    "url": f"https://www.youtube.com/watch?v={video_id}",
                    "thumbnail": item["snippet"]["thumbnails"]["high"]["url"] if "high" in item["snippet"]["thumbnails"] else item["snippet"]["thumbnails"]["default"]["url"]
                })
                if len(recommendations) >= num_recommendations:
                    return recommendations
        return recommendations
    except Exception as e:
        return []