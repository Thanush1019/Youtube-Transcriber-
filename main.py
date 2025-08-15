from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import yt_dlp
import os
from deepgram import Deepgram
import asyncio
import re
from typing import List, Optional

from dotenv import load_dotenv
import os

load_dotenv()
DEEPGRAM_API_KEY = os.getenv("DEEPGRAM_API_KEY")

# Load Deepgram API key from environment variable
DEEPGRAM_API_KEY = os.getenv("DEEPGRAM_API_KEY")
dg_client = Deepgram(DEEPGRAM_API_KEY)
app = FastAPI()

# Create downloads directory if it doesn't exist
os.makedirs("downloads", exist_ok=True)

class VideoURL(BaseModel):
    url: str

class VideoResponse(BaseModel):
    transcript: str
    summary: str
    download_url: str
    filename: str
    related_videos: List[dict]
    video_info: dict

# Function to transcribe audio file with Deepgram
async def transcribe_audio(file_path):
    with open(file_path, "rb") as audio:
        source = {'buffer': audio, 'mimetype': 'audio/mp3'}
        response = await dg_client.transcription.prerecorded(source, {'punctuate': True})
    return response['results']['channels'][0]['alternatives'][0]['transcript']

# Function to generate summary from transcript
def generate_summary(transcript: str) -> str:
    sentences = transcript.split('. ')
    if len(sentences) <= 3:
        return transcript
    
    # Simple extractive summary - take first and last few sentences
    summary_sentences = sentences[:2] + sentences[-1:]
    return '. '.join(summary_sentences)

# Function to extract video info and related videos
def get_video_info_and_related(url: str):
    ydl_opts = {
        'quiet': True,
        'no_warnings': True,
        'extract_flat': False,
    }
    
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        try:
            info = ydl.extract_info(url, download=False)
            
            video_info = {
                'title': info.get('title', 'Unknown'),
                'description': info.get('description', '')[:200] + '...' if info.get('description') else '',
                'duration': info.get('duration', 0),
                'view_count': info.get('view_count', 0),
                'uploader': info.get('uploader', 'Unknown')
            }
            
            # Extract related videos from the webpage data
            related_videos = []
            if 'entries' in info:
                for entry in info['entries'][:5]:  # Limit to 5 related videos
                    if entry:
                        related_videos.append({
                            'title': entry.get('title', 'Unknown'),
                            'url': f"https://www.youtube.com/watch?v={entry.get('id', '')}",
                            'duration': entry.get('duration', 0)
                        })
            
            return video_info, related_videos
            
        except Exception as e:
            return {'title': 'Error extracting info', 'error': str(e)}, []

# API endpoint
@app.post("/transcribe", response_model=VideoResponse)
async def transcribe_video(data: VideoURL):
    try:
        # Extract video ID
        vid_id = data.url.split("v=")[-1].split("&")[0]
        audio_filename = f"{vid_id}.mp3"
        audio_path = os.path.join("downloads", audio_filename)

        # Get video info and related videos first
        video_info, related_videos = get_video_info_and_related(data.url)

        # Check if audio file already exists
        if not os.path.exists(audio_path):
            # yt-dlp download options
            ydl_opts = {
                'format': 'bestaudio/best',
                'outtmpl': os.path.join("downloads", vid_id),  # base name without extension
                # 'cookies': '/home/thanush/cookies.txt',  # temporarily disabled
                'postprocessors': [{
                    'key': 'FFmpegExtractAudio',
                    'preferredcodec': 'mp3',
                    'preferredquality': '192',
                }],
                'prefer_ffmpeg': True,
                'extractor_args': {'youtube': {'skip': ['hls', 'dash']}},
                'user_agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            }

            # Download the video as mp3
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([data.url])

            # After download, ensure the file is in the right location
            for f in os.listdir('downloads'):
                if f.startswith(vid_id) and f.endswith(".mp3"):
                    old_path = os.path.join("downloads", f)
                    if old_path != audio_path:
                        os.rename(old_path, audio_path)
                    break

        # Transcribe audio
        transcript = await transcribe_audio(audio_path)
        
        # Generate summary
        summary = generate_summary(transcript)
        
        # Create download URL
        download_url = f"/download/{audio_filename}"

        return VideoResponse(
            transcript=transcript,
            summary=summary,
            download_url=download_url,
            filename=audio_filename,
            related_videos=related_videos,
            video_info=video_info
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error processing video: {str(e)}")

# Download endpoint for audio files
@app.get("/download/{filename}")
async def download_audio(filename: str):
    file_path = os.path.join("downloads", filename)
    if os.path.exists(file_path):
        return FileResponse(
            path=file_path,
            filename=filename,
            media_type='audio/mpeg'
        )
    else:
        raise HTTPException(status_code=404, detail="File not found")
