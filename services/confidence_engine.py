"""
Confidence Engine
Calculates confidence scores for extracted fields based on OCR-Qwen agreement and validation.
"""

import logging
from typing import Dict, Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/confidence_engine.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


def calculate_field_confidence(
    field_name: str,
    comparison: Dict,
    validated_value: Optional[str]
) -> float:
    """
    Calculate confidence score for a single field.
    
    Args:
        field_name: Name of the field
        comparison: Comparison result for this field
        validated_value: Validated value (None if invalid)
        
    Returns:
        Confidence score (0.00 to 0.99)
    """
    ocr_match = comparison.get('ocr')
    qwen_match = comparison.get('qwen')
    is_match = comparison.get('match', False)
    
    # If both values are None, confidence is 0
    if ocr_match is None and qwen_match is None:
        return 0.00
    
    # If values match exactly and validated
    if is_match and validated_value is not None:
        return 0.99
    
    # If values match but not validated
    if is_match and validated_value is None:
        return 0.85
    
    # If values don't match but one is validated
    if not is_match and validated_value is not None:
        return 0.85
    
    # If values don't match and neither is validated
    if not is_match and validated_value is None:
        return 0.40
    
    # Default fallback
    return 0.50


def calculate_confidence(
    comparison: Dict,
    validated_fields: Dict
) -> Dict:
    """
    Calculate confidence scores for all fields.
    
    Args:
        comparison: Dictionary with comparison results
        validated_fields: Dictionary with validated fields
        
    Returns:
        Dictionary with confidence scores
    """
    logger.info("Calculating confidence scores")
    
    fields = ['name', 'dob', 'aadhaar_number', 'pan_number', 'address', 'gender']
    
    confidence = {}
    
    for field in fields:
        field_comparison = comparison.get(field, {})
        validated_value = validated_fields.get(field)
        
        confidence_score = calculate_field_confidence(
            field,
            field_comparison,
            validated_value
        )
        
        confidence[field] = round(confidence_score, 2)
        
        logger.info(
            f"Confidence for '{field}': {confidence[field]} "
            f"(match={field_comparison.get('match')}, "
            f"validated={validated_value is not None})"
        )
    
    # Calculate overall confidence
    valid_confidences = [v for v in confidence.values() if v > 0]
    if valid_confidences:
        overall_confidence = sum(valid_confidences) / len(valid_confidences)
    else:
        overall_confidence = 0.00
    
    logger.info(f"Overall confidence: {overall_confidence:.2f}")
    
    return confidence


def determine_final_values(
    comparison: Dict,
    validated_fields: Dict
) -> Dict:
    """
    Determine final values for each field based on comparison and validation.
    
    Args:
        comparison: Dictionary with comparison results
        validated_fields: Dictionary with validated fields
        
    Returns:
        Dictionary with final values
    """
    logger.info("Determining final field values")
    
    fields = ['name', 'dob', 'aadhaar_number', 'pan_number', 'address', 'gender']
    
    final_values = {}
    
    for field in fields:
        field_comparison = comparison.get(field, {})
        validated_value = validated_fields.get(field)
        
        # If validated value exists, use it
        if validated_value is not None:
            final_values[field] = validated_value
            logger.info(f"Field '{field}': Using validated value: {validated_value}")
        else:
            # Use OCR value as default if available
            ocr_value = field_comparison.get('ocr')
            qwen_value = field_comparison.get('qwen')
            
            if ocr_value is not None:
                final_values[field] = ocr_value
                logger.info(f"Field '{field}': Using OCR value (no validation): {ocr_value}")
            elif qwen_value is not None:
                final_values[field] = qwen_value
                logger.info(f"Field '{field}': Using Qwen value (no validation): {qwen_value}")
            else:
                final_values[field] = None
                logger.info(f"Field '{field}': No value available, set to null")
    
    return final_values
