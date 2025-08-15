# YouTube Transcriber

Enhanced YouTube video transcriber with audio download capabilities.

## Features
- YouTube video transcription using Deepgram API
- Downloadable audio files (MP3 format)
- Video summary/gist generation
- Related video URLs extraction
- Complete video metadata
- FastAPI web interface with Swagger docs

## Setup
1. Create virtual environment: `python -m venv venv`
2. Activate: `source venv/bin/activate`
3. Install dependencies: `pip install fastapi uvicorn yt-dlp deepgram-sdk python-dotenv`
4. Create .env file with your DEEPGRAM_API_KEY
5. Run: `uvicorn main:app --reload`
6. Visit: http://localhost:8000/docs

## API Usage
POST /transcribe with JSON: {\url\: \YOUTUBE_URL\}

