"""
Qwen2.5-VL Extraction Service
Extracts fields from documents using Qwen2.5-VL-3B-Instruct model.
"""

import json
import logging
import re
from typing import Dict, Optional
from transformers import pipeline

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/qwen_extractor.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Global pipeline instance (lazy loading)
_qwen_pipeline = None


def get_qwen_pipeline():
    """
    Get or initialize Qwen2.5-VL-3B pipeline.
    
    Returns:
        Pipeline instance
    """
    global _qwen_pipeline
    
    if _qwen_pipeline is None:
        try:
            logger.info("Initializing Qwen2.5-VL-3B-Instruct pipeline...")
            logger.info("This may take a moment on first load...")
            
            _qwen_pipeline = pipeline(
                "image-text-to-text",
                model="Qwen/Qwen2.5-VL-3B-Instruct"
            )
            
            logger.info("Qwen2.5-VL-3B-Instruct pipeline initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize Qwen2.5-VL pipeline: {str(e)}")
            raise
    
    return _qwen_pipeline


def create_prompt(document_type: str) -> str:
    """
    Create extraction prompt based on document type.
    
    Args:
        document_type: Type of document
        
    Returns:
        Prompt string
    """
    prompt = f"""You are an expert document information extraction system. Analyze this {document_type} card image carefully and extract the following fields.

Return ONLY a valid JSON object with the following structure. Do not include any explanation or markdown formatting. Use null for any fields that cannot be found.

{{
  "name": "Full name as it appears on the document",
  "dob": "Date of birth in DD/MM/YYYY format",
  "aadhaar_number": "12-digit Aadhaar number if present",
  "pan_number": "10-character PAN number if present (format: ABCDE1234F)",
  "address": "Full address as it appears on the document",
  "gender": "Male/Female/Other",
  "document_type": "{document_type}"
}}

Important:
- Extract information exactly as it appears on the document
- For dates, use DD/MM/YYYY format (e.g., 21/08/1994)
- Aadhaar number is 12 digits (may have spaces)
- PAN number is 10 characters (5 letters, 4 digits, 1 letter)
- Return null for fields not found on this document type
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
        # Remove any markdown code blocks if present
        response_text = response_text.strip()
        
        # Remove markdown code blocks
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


def extract_with_qwen(image_path: str, document_type: str = "Unknown") -> Dict:
    """
    Extract fields from document using Qwen2.5-VL-3B.
    
    Args:
        image_path: Path to preprocessed image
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
        logger.info(f"Starting Qwen2.5-VL-3B extraction for: {document_type}")
        
        # Get pipeline
        pipe = get_qwen_pipeline()
        
        # Create prompt
        prompt = create_prompt(document_type)
        
        # Prepare messages
        messages = [
            {
                "role": "user",
                "content": [
                    {"type": "image", "image": image_path},
                    {"type": "text", "text": prompt}
                ]
            }
        ]
        
        # Run inference
        logger.info("Running Qwen inference...")
        result = pipe(text=messages, max_new_tokens=512)
        
        # Extract response text
        response_text = result[0]['generated_text'][-1]['content']
        logger.info(f"Qwen response: {response_text[:300]}")
        
        # Parse JSON
        parsed = parse_json_response(response_text)
        
        # Merge with default to ensure all fields exist
        default_result.update(parsed)
        logger.info(f"Qwen extraction successful")
        
        return default_result
        
    except Exception as e:
        logger.error(f"Error in Qwen2.5-VL extraction: {str(e)}")
        logger.warning("Falling back to empty result (PaddleOCR will handle extraction)")
        return default_result
