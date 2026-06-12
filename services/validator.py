"""
Validator Service
Validates extracted fields (PAN, Aadhaar, DOB) and normalizes values.
"""

import re
import logging
from typing import Optional
from dateutil import parser as date_parser

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/validator.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


def validate_pan(pan: str) -> bool:
    """
    Validate PAN number format.
    PAN format: ABCDE1234F (5 letters, 4 digits, 1 letter)
    
    Args:
        pan: PAN number string
        
    Returns:
        True if valid, False otherwise
    """
    if not pan:
        return False
    
    # Remove spaces and convert to uppercase
    pan = pan.strip().upper()
    
    # PAN regex pattern
    pattern = r'^[A-Z]{5}[0-9]{4}[A-Z]$'
    
    is_valid = bool(re.match(pattern, pan))
    
    if is_valid:
        logger.info(f"PAN validation successful: {pan[:3]}****{pan[-1]}")
    else:
        logger.warning(f"PAN validation failed: {pan}")
    
    return is_valid


def validate_aadhaar(aadhaar: str) -> bool:
    """
    Validate Aadhaar number.
    Must be exactly 12 digits.
    
    Args:
        aadhaar: Aadhaar number string
        
    Returns:
        True if valid, False otherwise
    """
    if not aadhaar:
        return False
    
    # Remove spaces, dashes, and other separators
    aadhaar = re.sub(r'[^0-9]', '', aadhaar)
    
    # Must be exactly 12 digits
    pattern = r'^\d{12}$'
    
    is_valid = bool(re.match(pattern, aadhaar))
    
    if is_valid:
        logger.info(f"Aadhaar validation successful: {aadhaar[:4]}****{aadhaar[8:]}")
    else:
        logger.warning(f"Aadhaar validation failed: {aadhaar}")
    
    return is_valid


def validate_and_normalize_dob(dob: str) -> Optional[str]:
    """
    Validate and normalize date of birth.
    Returns YYYY-MM-DD for full dates, or just YYYY if only year is provided.
    
    Args:
        dob: Date string in various formats
        
    Returns:
        Normalized date string (YYYY-MM-DD or YYYY) or None if invalid
    """
    if not dob:
        return None
    
    # If it's just a 4-digit year, return as-is (don't add month/day)
    if re.match(r'^\d{4}$', dob.strip()):
        year = int(dob.strip())
        if 1900 <= year <= 2026:
            logger.info(f"DOB year kept as-is: {year}")
            return str(year)
        else:
            logger.warning(f"DOB year out of range: {year}")
            return None
    
    try:
        # Try to parse the date using dateutil
        parsed_date = date_parser.parse(dob, dayfirst=True)
        
        # Validate reasonable date range (1900-2026)
        if parsed_date.year < 1900 or parsed_date.year > 2026:
            logger.warning(f"DOB out of reasonable range: {dob}")
            return None
        
        # Normalize to YYYY-MM-DD format
        normalized = parsed_date.strftime('%Y-%m-%d')
        
        logger.info(f"DOB normalized: {dob} -> {normalized}")
        return normalized
        
    except Exception as e:
        logger.warning(f"Could not parse DOB '{dob}': {str(e)}")
        
        # Try manual regex parsing as fallback
        dob_clean = dob.strip()
        
        # Pattern: DD/MM/YYYY or DD-MM-YYYY
        match = re.match(r'(\d{1,2})[/\-](\d{1,2})[/\-](\d{4})', dob_clean)
        if match:
            day, month, year = match.groups()
            day, month, year = int(day), int(month), int(year)
            
            if 1 <= month <= 12 and 1 <= day <= 31 and 1900 <= year <= 2026:
                normalized = f"{year:04d}-{month:02d}-{day:02d}"
                logger.info(f"DOB normalized (regex): {dob} -> {normalized}")
                return normalized
        
        # Pattern: YYYY/MM/DD or YYYY-MM-DD
        match = re.match(r'(\d{4})[/\-](\d{1,2})[/\-](\d{1,2})', dob_clean)
        if match:
            year, month, day = match.groups()
            day, month, year = int(day), int(month), int(year)
            
            if 1 <= month <= 12 and 1 <= day <= 31 and 1900 <= year <= 2026:
                normalized = f"{year:04d}-{month:02d}-{day:02d}"
                logger.info(f"DOB normalized (regex): {dob} -> {normalized}")
                return normalized
        
        return None


def validate_gender(gender: str) -> Optional[str]:
    """
    Validate and normalize gender.
    
    Args:
        gender: Gender string
        
    Returns:
        Normalized gender (Male/Female/Other) or None
    """
    if not gender:
        return None
    
    gender_lower = gender.strip().lower()
    
    if gender_lower in ['male', 'm']:
        return 'Male'
    elif gender_lower in ['female', 'f']:
        return 'Female'
    elif gender_lower in ['transgender', 'other', 'o']:
        return 'Other'
    
    logger.warning(f"Invalid gender value: {gender}")
    return None


def validate_name(name: str) -> Optional[str]:
    """
    Validate name field.
    
    Args:
        name: Name string
        
    Returns:
        Cleaned name or None
    """
    if not name:
        return None
    
    # Clean up name
    name = ' '.join(name.strip().split())
    
    # Name should be at least 2 characters
    if len(name) < 2:
        logger.warning(f"Name too short: {name}")
        return None
    
    # Name should not be just numbers
    if name.isdigit():
        logger.warning(f"Name appears to be numeric: {name}")
        return None
    
    return name.upper()


def validate_address(address: str) -> Optional[str]:
    """
    Validate address field.
    
    Args:
        address: Address string
        
    Returns:
        Cleaned address or None
    """
    if not address:
        return None
    
    # Clean up address
    address = ' '.join(address.strip().split())
    
    # Address should be reasonably long
    if len(address) < 10:
        logger.warning(f"Address too short: {address}")
        return None
    
    return address


def validate_all_fields(fields: dict) -> dict:
    """
    Validate all extracted fields.
    
    Args:
        fields: Dictionary with extracted fields
        
    Returns:
        Dictionary with validated fields (invalid fields set to None)
    """
    logger.info("Starting field validation")
    
    validated = {}
    
    # Validate name
    validated['name'] = validate_name(fields.get('name'))
    
    # Validate PAN
    pan = fields.get('pan_number')
    if pan and validate_pan(pan):
        validated['pan_number'] = pan.strip().upper()
    else:
        validated['pan_number'] = None
    
    # Validate Aadhaar
    aadhaar = fields.get('aadhaar_number')
    if aadhaar and validate_aadhaar(aadhaar):
        validated['aadhaar_number'] = re.sub(r'[^0-9]', '', aadhaar)
    else:
        validated['aadhaar_number'] = None
    
    # Validate and normalize DOB
    validated['dob'] = validate_and_normalize_dob(fields.get('dob'))
    
    # Validate address
    validated['address'] = validate_address(fields.get('address'))
    
    # Validate gender
    validated['gender'] = validate_gender(fields.get('gender'))
    
    # Log validation results
    for field, value in validated.items():
        status = "[OK]" if value else "[FAIL]"
        logger.info(f"{status} {field}: {value}")
    
    return validated
