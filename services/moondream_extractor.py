"""
Moondream2 Extraction Service
Extracts fields from documents using Moondream2 lightweight vision model.
Lightweight alternative to Qwen2.5-VL - only 1.6B parameters, works on CPU.
"""

import json
import logging
import re
from typing import Dict
from PIL import Image
import moondream as md

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/moondream_extractor.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Global Moondream model instance (lazy loading)
_model = None


def get_moondream_model():
    """
    Get or initialize Moondream2 model.
    
    Returns:
        Moondream model instance
    """
    global _model
    
    if _model is None:
        try:
            logger.info("Initializing Moondream2 model (1.6B parameters)...")
            logger.info("This may take a moment on first load...")
            
            # Load Moondream2 model
            _model = md.vl()
            
            logger.info("Moondream2 model initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize Moondream2 model: {str(e)}")
            raise
    
    return _model


def create_prompt(document_type: str) -> str:
    """
    Create extraction prompt based on document type.
    
    Args:
        document_type: Type of document
        
    Returns:
        Prompt string
    """
    prompt = f"""Extract the following information from this {document_type} card image. Return ONLY a JSON object with the extracted fields. Use null for any fields not found.

{{
  "name": "Full name as it appears",
  "dob": "Date of birth in DD/MM/YYYY format",
  "aadhaar_number": "12-digit Aadhaar number if present",
  "pan_number": "10-character PAN number if present",
  "address": "Full address if present",
  "gender": "Male/Female/Other if present"
}}

Important:
- Extract information exactly as it appears
- For dates, use DD/MM/YYYY format
- Aadhaar number is 12 digits
- PAN number is 10 characters (ABCDE1234F format)
- Return null for fields not found
- Return ONLY the JSON object, nothing else"""

    return prompt


def parse_json_response(response_text: str) -> Dict:
    """
    Parse JSON from model response.
    
    Args:
        response_text: Raw response text
        
    Returns:
        Parsed dictionary
    """
    try:
        # Try to find JSON in the response
        response_text = response_text.strip()
        
        # Remove markdown code blocks if present
        json_match = re.search(r'```json\s*(.*?)\s*```', response_text, re.DOTALL)
        if json_match:
            response_text = json_match.group(1)
        
        # Try to parse JSON
        result = json.loads(response_text)
        return result
        
    except json.JSONDecodeError as e:
        logger.error(f"Failed to parse JSON response: {str(e)}")
        logger.error(f"Response text: {response_text[:500]}")
        
        # Try to extract JSON using regex
        json_match = re.search(r'\{.*\}', response_text, re.DOTALL)
        if json_match:
            try:
                result = json.loads(json_match.group(0))
                logger.info("Successfully extracted JSON using regex")
                return result
            except:
                pass
        
        return {}


def extract_with_moondream(image_path: str, document_type: str = "Unknown") -> Dict:
    """
    Extract fields from document using Moondream2.
    
    Args:
        image_path: Path to image
        document_type: Type of document
        
    Returns:
        Dictionary with extracted fields
    """
    default_result = {
        'name': None,
        'dob': None,
        'aadhaar_number': None,
        'pan_number': None,
        'address': None,
        'gender': None,
        'document_type': document_type
    }
    
    try:
        logger.info(f"Starting Moondream2 extraction for: {document_type}")
        
        # Get model
        model = get_moondream_model()
        
        # Load image
        image = Image.open(image_path)
        
        # Create prompt
        prompt = create_prompt(document_type)
        
        # Run inference
        logger.info("Running Moondream inference...")
        response = model.query(image, prompt)
        
        # Extract response text
        response_text = response['answer']
        logger.info(f"Moondream response: {response_text[:300]}")
        
        # Parse JSON
        parsed = parse_json_response(response_text)
        
        # Merge with default to ensure all fields exist
        default_result.update(parsed)
        logger.info(f"Moondream extraction successful")
        
        return default_result
        
    except Exception as e:
        logger.error(f"Error in Moondream2 extraction: {str(e)}")
        logger.warning("Falling back to empty result (PaddleOCR will handle extraction)")
        return default_result
