"""
Document Classification Service
Identifies document type (Aadhaar, PAN, or Unknown) using keyword detection.
"""

import logging
import re
from typing import Optional
from services.ocr_service import get_ocr_instance

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/classifier.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Document type keywords
AADHAAR_KEYWORDS = [
    'aadhaar', 'uidai', 'आधार', 'unique identification',
    'government of india', 'भारत सरकार'
]

PAN_KEYWORDS = [
    'pan', 'income tax', 'इनकम टैक्स', 'permanent account number',
    'income tax department', 'भारत आयकर विभाग'
]


def extract_text_from_image(image_path: str) -> str:
    """
    Extract text from image using PaddleOCR.
    
    Args:
        image_path: Path to the image
        
    Returns:
        Extracted text
    """
    try:
        # Use PaddleOCR for text extraction
        ocr = get_ocr_instance()
        ocr_result = ocr.ocr(image_path)
        
        full_text = ""
        if ocr_result and len(ocr_result) > 0:
            for page in ocr_result:
                if page:
                    for line in page:
                        if len(line) >= 2 and len(line[1]) >= 1:
                            full_text += line[1][0] + "\n"  # Use newline
        
        logger.info(f"Extracted {len(full_text)} characters from image")
        return full_text.lower()
        
    except Exception as e:
        logger.error(f"Error extracting text: {str(e)}")
        return ""


def classify_document(image_path: str) -> str:
    """
    Classify document type based on keyword detection.
    
    Args:
        image_path: Path to the preprocessed image
        
    Returns:
        Document type: "Aadhaar", "PAN", or "Unknown"
    """
    try:
        logger.info(f"Classifying document: {image_path}")
        
        # Extract text from image
        text = extract_text_from_image(image_path)
        
        if not text:
            logger.warning("No text extracted, returning Unknown")
            return "Unknown"
        
        # Check for Aadhaar keywords
        aadhaar_score = sum(1 for keyword in AADHAAR_KEYWORDS if keyword.lower() in text)
        
        # Check for PAN keywords
        pan_score = sum(1 for keyword in PAN_KEYWORDS if keyword.lower() in text)
        
        # Also check for PAN number pattern
        pan_pattern = r'[A-Z]{5}[0-9]{4}[A-Z]'
        if re.search(pan_pattern, text.upper()):
            pan_score += 2
        
        # Also check for Aadhaar number pattern (12 digits)
        aadhaar_pattern = r'\b\d{4}\s?\d{4}\s?\d{4}\b'
        if re.search(aadhaar_pattern, text):
            aadhaar_score += 2
        
        logger.info(f"Classification scores - Aadhaar: {aadhaar_score}, PAN: {pan_score}")
        
        # Determine document type
        if aadhaar_score > pan_score and aadhaar_score >= 1:
            document_type = "Aadhaar"
        elif pan_score > aadhaar_score and pan_score >= 1:
            document_type = "PAN"
        else:
            document_type = "Unknown"
        
        logger.info(f"Document classified as: {document_type}")
        return document_type
        
    except Exception as e:
        logger.error(f"Error classifying document: {str(e)}")
        return "Unknown"
