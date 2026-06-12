"""
Comparison Engine
Compares OCR and Qwen extraction results field by field.
"""

import re
import logging
from typing import Dict, Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/comparison_engine.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


def normalize_value(value: Optional[str], field_name: str) -> Optional[str]:
    """
    Normalize a field value for comparison.
    
    Args:
        value: Field value
        field_name: Name of the field
        
    Returns:
        Normalized value
    """
    if value is None:
        return None
    
    # Convert to string and strip whitespace
    value = str(value).strip()
    
    if not value or value.lower() in ['null', 'none', '']:
        return None
    
    # Field-specific normalization
    if field_name == 'name':
        # Uppercase and remove extra spaces
        value = ' '.join(value.upper().split())
        
    elif field_name == 'dob':
        # Normalize date format
        value = normalize_date(value)
        
    elif field_name in ['aadhaar_number', 'pan_number']:
        # Remove spaces and special characters, uppercase
        value = re.sub(r'[^A-Z0-9]', '', value.upper())
        
    elif field_name == 'gender':
        # Normalize gender
        value_lower = value.lower()
        if 'male' in value_lower or value_lower == 'm':
            value = 'Male'
        elif 'female' in value_lower or value_lower == 'f':
            value = 'Female'
        elif 'transgender' in value_lower or 'other' in value_lower:
            value = 'Other'
        else:
            value = value.capitalize()
            
    elif field_name == 'address':
        # Uppercase and normalize spaces
        value = ' '.join(value.upper().split())
        # Remove extra punctuation
        value = re.sub(r'\s+', ' ', value)
    
    return value if value else None


def normalize_date(date_str: str) -> Optional[str]:
    """
    Normalize date string to YYYY-MM-DD format.
    
    Args:
        date_str: Date string in various formats
        
    Returns:
        Normalized date string or None
    """
    if not date_str:
        return None
    
    try:
        # Remove any time component
        date_str = date_str.split()[0]
        
        # Try various date formats
        patterns = [
            (r'(\d{2})[/\-](\d{2})[/\-](\d{4})', (3, 2, 1)),  # DD/MM/YYYY or DD-MM-YYYY
            (r'(\d{4})[/\-](\d{2})[/\-](\d{2})', (1, 2, 3)),  # YYYY/MM/DD or YYYY-MM-DD
        ]
        
        for pattern, group_order in patterns:
            match = re.match(pattern, date_str)
            if match:
                groups = match.groups()
                year = int(groups[group_order[0] - 1])
                month = int(groups[group_order[1] - 1])
                day = int(groups[group_order[2] - 1])
                
                # Validate date components
                if 1 <= month <= 12 and 1 <= day <= 31 and 1900 <= year <= 2100:
                    return f"{year:04d}-{month:02d}-{day:02d}"
        
        return date_str
        
    except Exception as e:
        logger.warning(f"Could not normalize date '{date_str}': {str(e)}")
        return date_str


def compare_values(ocr_value: Optional[str], qwen_value: Optional[str], field_name: str) -> Dict:
    """
    Compare two field values.
    
    Args:
        ocr_value: Value from OCR
        qwen_value: Value from Qwen
        field_name: Name of the field
        
    Returns:
        Comparison result dictionary
    """
    # Normalize both values
    ocr_normalized = normalize_value(ocr_value, field_name)
    qwen_normalized = normalize_value(qwen_value, field_name)
    
    # Check if they match
    match = False
    if ocr_normalized is not None and qwen_normalized is not None:
        match = ocr_normalized == qwen_normalized
    elif ocr_normalized is None and qwen_normalized is None:
        match = True  # Both None is considered a match
    
    return {
        'ocr': ocr_value,
        'qwen': qwen_value,
        'ocr_normalized': ocr_normalized,
        'qwen_normalized': qwen_normalized,
        'match': match
    }


def compare_fields(ocr_result: Dict, qwen_result: Dict) -> Dict:
    """
    Compare all fields from OCR and Qwen results.
    
    Args:
        ocr_result: Dictionary with OCR extracted fields
        qwen_result: Dictionary with Qwen extracted fields
        
    Returns:
        Dictionary with comparison results for each field
    """
    logger.info("Starting field comparison between OCR and Qwen results")
    
    fields = ['name', 'dob', 'aadhaar_number', 'pan_number', 'address', 'gender']
    
    comparison = {}
    
    for field in fields:
        ocr_value = ocr_result.get(field)
        qwen_value = qwen_result.get(field)
        
        field_comparison = compare_values(ocr_value, qwen_value, field)
        comparison[field] = field_comparison
        
        logger.info(
            f"Field '{field}': "
            f"OCR='{ocr_value}', "
            f"Qwen='{qwen_value}', "
            f"Match={field_comparison['match']}"
        )
    
    # Calculate overall match percentage
    matches = sum(1 for field in fields if comparison[field]['match'])
    match_percentage = (matches / len(fields)) * 100
    
    logger.info(f"Overall match: {matches}/{len(fields)} fields ({match_percentage:.1f}%)")
    
    return comparison
