import shutil
import uuid
import os
import logging
from pathlib import Path
from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
import subprocess

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Video Compressor API", version="1.0.0")

# CORS configuration - restrict to specific origins for security
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",  # React dev server
        "http://localhost:5173",  # Vite dev server
        "http://127.0.0.1:3000",
        "http://127.0.0.1:5173"
    ],
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

# Configuration
UPLOAD_DIR = Path.cwd() / "videos"
UPLOAD_DIR.mkdir(exist_ok=True)

# File validation settings
ALLOWED_EXTENSIONS = {'.mp4', '.mov', '.avi', '.mkv', '.wmv', '.flv', '.webm'}
ALLOWED_MIME_TYPES = {
    'video/mp4', 'video/quicktime', 'video/x-msvideo', 
    'video/x-matroska', 'video/x-ms-wmv', 'video/x-flv', 'video/webm'
}
MAX_FILE_SIZE = 500 * 1024 * 1024  # 500MB limit

def get_ffmpeg_path():
    """Get FFmpeg path from environment or system PATH"""
    ffmpeg_path = os.getenv('FFMPEG_PATH', 'ffmpeg')
    return ffmpeg_path

def validate_video_file(file: UploadFile) -> tuple[bool, str]:
    """Validate uploaded video file"""
    if not file.filename:
        return False, "No filename provided"
    
    # Check file extension
    extension = Path(file.filename).suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        return False, f"Unsupported file type. Allowed: {', '.join(ALLOWED_EXTENSIONS)}"
    
    # Check MIME type
    if file.content_type and file.content_type not in ALLOWED_MIME_TYPES:
        return False, f"Invalid MIME type: {file.content_type}"
    
    return True, "Valid file"

def get_file_size(file_path: Path) -> int:
    """Get file size in bytes"""
    return file_path.stat().st_size

@app.get("/")
def read_root():
    return {
        "message": "Welcome to the Video Compressor API!",
        "version": "1.0.0",
        "endpoints": {
            "compress": "/compress/ (POST)",
            "health": "/health (GET)"
        }
    }

@app.get("/health")
def health_check():
    """Health check endpoint"""
    try:
        # Test if FFmpeg is available
        ffmpeg_path = get_ffmpeg_path()
        result = subprocess.run([ffmpeg_path, '-version'], 
                              capture_output=True, text=True, timeout=5)
        ffmpeg_available = result.returncode == 0
    except Exception:
        ffmpeg_available = False
    
    return {
        "status": "healthy" if ffmpeg_available else "degraded",
        "ffmpeg_available": ffmpeg_available,
        "upload_dir": str(UPLOAD_DIR),
        "max_file_size_mb": MAX_FILE_SIZE // (1024 * 1024)
    }

@app.post("/compress/")
async def compress_video(file: UploadFile = File(...)):
    """Compress uploaded video file"""
    
    if not file:
        raise HTTPException(status_code=400, detail="No video file provided")

    # Validate file
    is_valid, validation_message = validate_video_file(file)
    if not is_valid:
        raise HTTPException(status_code=400, detail=validation_message)

    # Generate unique filenames
    file_id = str(uuid.uuid4())
    original_filename = file.filename
    file_extension = Path(original_filename).suffix.lower()
    
    unique_original_filename = f"{file_id}-original{file_extension}"
    unique_compressed_filename = f"{file_id}-compressed{file_extension}"
    
    original_path = UPLOAD_DIR / unique_original_filename
    compressed_path = UPLOAD_DIR / unique_compressed_filename

    try:
        logger.info(f"Starting compression for file: {original_filename}")
        
        # Save uploaded file
        with open(original_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        # Check file size
        file_size = get_file_size(original_path)
        if file_size > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=413, 
                detail=f"File too large. Maximum size: {MAX_FILE_SIZE // (1024 * 1024)}MB"
            )

        logger.info(f"File saved. Size: {file_size / (1024 * 1024):.2f}MB")

        # Get FFmpeg path
        ffmpeg_path = get_ffmpeg_path()

        # Compression command with better quality settings
        command = [
            ffmpeg_path,
            '-i', str(original_path),
            '-c:v', 'libx264',          # Video codec
            '-crf', '23',               # Constant Rate Factor (lower = better quality)
            '-preset', 'medium',        # Encoding speed vs compression ratio
            '-c:a', 'aac',              # Audio codec
            '-b:a', '128k',             # Audio bitrate
            '-movflags', '+faststart',  # Enable fast start for web playback
            '-y',                       # Overwrite output file if exists
            str(compressed_path)
        ]

        logger.info("Starting FFmpeg compression...")
        
        # Run FFmpeg with timeout
        process = subprocess.run(
            command, 
            check=True, 
            capture_output=True, 
            text=True,
            timeout=300  # 5 minute timeout
        )

        # Check if compressed file was created
        if not compressed_path.exists():
            raise HTTPException(status_code=500, detail="Compression failed - output file not created")

        # Get file sizes for comparison
        original_size = file_size
        compressed_size = get_file_size(compressed_path)
        compression_ratio = ((original_size - compressed_size) / original_size) * 100

        logger.info(f"Compression completed. Original: {original_size / (1024 * 1024):.2f}MB, "
                   f"Compressed: {compressed_size / (1024 * 1024):.2f}MB, "
                   f"Reduction: {compression_ratio:.1f}%")

        return {
            "success": True,
            "message": "Video compressed successfully",
            "compressed_video_url": f"videos/{unique_compressed_filename}",
            "original_filename": original_filename,
            "file_id": file_id,
            "stats": {
                "original_size_mb": round(original_size / (1024 * 1024), 2),
                "compressed_size_mb": round(compressed_size / (1024 * 1024), 2),
                "compression_ratio_percent": round(compression_ratio, 1)
            }
        }

    except subprocess.TimeoutExpired:
        logger.error(f"FFmpeg timeout for file: {original_filename}")
        raise HTTPException(status_code=408, detail="Compression timeout - file too large or complex")
    
    except subprocess.CalledProcessError as e:
        logger.error(f"FFmpeg error: {e.stderr}")
        error_message = "Compression failed"
        if "Invalid data found" in str(e.stderr):
            error_message = "Invalid or corrupted video file"
        elif "No such file" in str(e.stderr):
            error_message = "FFmpeg not found. Please install FFmpeg"
        raise HTTPException(status_code=500, detail=error_message)
    
    except Exception as e:
        logger.error(f"Unexpected error: {str(e)}")
        raise HTTPException(status_code=500, detail="An unexpected error occurred during compression")
    
    finally:
        # Clean up original file
        if original_path.exists():
            try:
                original_path.unlink()
                logger.info(f"Cleaned up original file: {unique_original_filename}")
            except Exception as e:
                logger.warning(f"Failed to clean up original file: {e}")

@app.delete("/videos/{file_id}")
async def delete_compressed_video(file_id: str):
    """Delete a compressed video file"""
    try:
        # Find and delete the compressed file
        for file_path in UPLOAD_DIR.glob(f"{file_id}-compressed.*"):
            file_path.unlink()
            logger.info(f"Deleted file: {file_path.name}")
            return {"message": "File deleted successfully"}
        
        raise HTTPException(status_code=404, detail="File not found")
    
    except Exception as e:
        logger.error(f"Error deleting file: {e}")
        raise HTTPException(status_code=500, detail="Failed to delete file")

# Mount static files directory
app.mount("/videos", StaticFiles(directory=UPLOAD_DIR), name="videos")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=True)