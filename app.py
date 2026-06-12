"""
AI-Powered Government Identity Document Processing System
FastAPI Application Entry Point
"""

import os
import uuid
import logging
import shutil
from pathlib import Path
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from typing import Optional

# Import services
from services.preprocessing import preprocess_image, convert_pdf_to_images
from services.classifier import classify_document
from services.ocr_service import extract_with_paddleocr
from services.moondream_extractor import extract_with_moondream
from services.comparison_engine import compare_fields
from services.validator import validate_all_fields
from services.confidence_engine import calculate_confidence, determine_final_values

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/app.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(
    title="AI Document Processing System",
    description="End-to-end AI-powered Government Identity Document Processing",
    version="1.0.0"
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Create necessary directories
for directory in ['uploads', 'outputs', 'logs', 'static', 'templates']:
    Path(directory).mkdir(parents=True, exist_ok=True)

# Mount static files
app.mount("/static", StaticFiles(directory="static"), name="static")

# Configuration
ALLOWED_EXTENSIONS = {'jpg', 'jpeg', 'png', 'pdf'}
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB


def validate_file(file: UploadFile) -> None:
    """
    Validate uploaded file.
    
    Args:
        file: Uploaded file object
        
    Raises:
        HTTPException: If file is invalid
    """
    # Check file extension
    if not file.filename:
        raise HTTPException(status_code=400, detail="No filename provided")
    
    extension = file.filename.rsplit('.', 1)[1].lower() if '.' in file.filename else ''
    
    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid file type. Allowed types: {', '.join(ALLOWED_EXTENSIONS)}"
        )
    
    # Check file size
    file.file.seek(0, 2)  # Seek to end
    file_size = file.file.tell()
    file.file.seek(0)  # Reset to beginning
    
    if file_size > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=400,
            detail=f"File too large. Maximum size: {MAX_FILE_SIZE / (1024*1024)} MB"
        )


def save_upload_file(file: UploadFile) -> str:
    """
    Save uploaded file to uploads directory.
    
    Args:
        file: Uploaded file object
        
    Returns:
        Path to saved file
    """
    # Generate unique filename
    extension = file.filename.rsplit('.', 1)[1].lower()
    unique_filename = f"{uuid.uuid4().hex}.{extension}"
    file_path = os.path.join('uploads', unique_filename)
    
    # Save file
    with open(file_path, 'wb') as buffer:
        shutil.copyfileobj(file.file, buffer)
    
    logger.info(f"File saved to: {file_path}")
    return file_path


@app.get("/")
async def root():
    """Serve the main page."""
    return FileResponse('templates/index.html')


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy"}


@app.post("/upload")
async def upload_document(file: UploadFile = File(...)):
    """
    Process uploaded document and extract information.
    
    Pipeline:
    1. Validate and save file
    2. Preprocess image
    3. Classify document type
    4. Extract with PaddleOCR-VL
    5. Extract with Qwen2.5-VL
    6. Compare results
    7. Validate fields
    8. Calculate confidence
    9. Return final JSON
    """
    try:
        logger.info(f"Received file upload: {file.filename}")
        
        # Step 1: Validate and save file
        validate_file(file)
        file_path = save_upload_file(file)
        
        # Handle PDF conversion
        if file.filename.lower().endswith('.pdf'):
            logger.info("Converting PDF to images")
            image_paths = convert_pdf_to_images(file_path)
            
            if not image_paths:
                raise HTTPException(status_code=400, detail="Failed to convert PDF")
            
            # Process first page only (can be extended)
            image_path = image_paths[0]
            logger.info(f"Processing first page: {image_path}")
        else:
            image_path = file_path
        
        # Step 2: Preprocess image (for classification only)
        logger.info("Starting image preprocessing")
        preprocessed_path = preprocess_image(image_path)
        logger.info(f"Preprocessed image: {preprocessed_path}")
        
        # Step 3: Classify document (use preprocessed for better classification)
        logger.info("Classifying document type")
        document_type = classify_document(preprocessed_path)
        logger.info(f"Document classified as: {document_type}")
        
        # Step 4: Extract with PaddleOCR (use ORIGINAL image - preprocessing damages OCR quality!)
        logger.info("Running PaddleOCR extraction on ORIGINAL image")
        ocr_result = extract_with_paddleocr(image_path, document_type)
        logger.info(f"OCR extraction complete: {len(ocr_result)} fields")
        
        # Step 5: Extract with Moondream2 (lightweight vision model)
        logger.info("Running Moondream2 extraction")
        moondream_result = extract_with_moondream(preprocessed_path, document_type)
        logger.info(f"Moondream extraction complete: {len(moondream_result)} fields")
        
        # Step 6: Compare results
        logger.info("Comparing PaddleOCR and Moondream results")
        comparison = compare_fields(ocr_result, moondream_result)
        
        # Step 7: Validate fields (use PaddleOCR as primary, Moondream for validation)
        logger.info("Validating extracted fields")
        validated_fields = validate_all_fields(ocr_result)
        
        # Step 8: Calculate confidence
        logger.info("Calculating confidence scores")
        confidence = calculate_confidence(comparison, validated_fields)
        
        # Step 9: Determine final values
        final_values = determine_final_values(comparison, validated_fields)
        
        # Build final response - use OCR results primarily
        # Only include fields relevant to the document type
        if document_type == "PAN":
            response = {
                "document_type": document_type,
                "fields": {
                    "name": final_values.get('name'),
                    "pan_number": final_values.get('pan_number'),
                    "dob": final_values.get('dob')
                },
                "confidence": {
                    "name": confidence.get('name', 0.00),
                    "pan_number": confidence.get('pan_number', 0.00),
                    "dob": confidence.get('dob', 0.00)
                },
                "note": "Using PaddleOCR + Moondream2 extraction for high accuracy."
            }
        elif document_type == "Aadhaar":
            response = {
                "document_type": document_type,
                "fields": {
                    "name": final_values.get('name'),
                    "aadhaar_number": final_values.get('aadhaar_number'),
                    "dob": final_values.get('dob'),
                    "address": final_values.get('address'),
                    "gender": final_values.get('gender')
                },
                "confidence": {
                    "name": confidence.get('name', 0.00),
                    "aadhaar_number": confidence.get('aadhaar_number', 0.00),
                    "dob": confidence.get('dob', 0.00),
                    "address": confidence.get('address', 0.00),
                    "gender": confidence.get('gender', 0.00)
                },
                "note": "Using PaddleOCR + Moondream2 extraction for high accuracy."
            }
        else:
            # Unknown - include all fields
            response = {
                "document_type": document_type,
                "fields": {
                    "name": final_values.get('name'),
                    "pan_number": final_values.get('pan_number'),
                    "aadhaar_number": final_values.get('aadhaar_number'),
                    "dob": final_values.get('dob'),
                    "address": final_values.get('address'),
                    "gender": final_values.get('gender')
                },
                "confidence": {
                    "name": confidence.get('name', 0.00),
                    "pan_number": confidence.get('pan_number', 0.00),
                    "aadhaar_number": confidence.get('aadhaar_number', 0.00),
                    "dob": confidence.get('dob', 0.00),
                    "address": confidence.get('address', 0.00),
                    "gender": confidence.get('gender', 0.00)
                },
                "note": "Using PaddleOCR + Moondream2 extraction for high accuracy."
            }
        
        logger.info("Document processing completed successfully")
        return response
        
    except HTTPException as e:
        logger.error(f"HTTP error: {e.detail}")
        raise
        
    except Exception as e:
        logger.error(f"Unexpected error processing document: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Error processing document: {str(e)}"
        )


if __name__ == "__main__":
    import uvicorn
    
    logger.info("Starting AI Document Processing System")
    uvicorn.run(
        "app:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )
