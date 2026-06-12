"""
PaddleOCR Text Extraction Service
Extracts text and fields from government identity documents using PaddleOCR.
"""

import logging
import re
from paddleocr import PaddleOCR
from typing import Dict, Optional
from dateutil import parser as date_parser

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/ocr_service.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Global PaddleOCR instance
_ocr_instance = None


def get_ocr_instance():
    """Get or initialize PaddleOCR instance."""
    global _ocr_instance
    if _ocr_instance is None:
        logger.info("Initializing PaddleOCR...")
        _ocr_instance = PaddleOCR(
            use_textline_orientation=True,
            lang='en',
            use_gpu=False
        )
        logger.info("PaddleOCR initialized successfully")
    return _ocr_instance


def extract_with_paddleocr(image_path: str, document_type: str = "Unknown") -> Dict:
    """
    Extract text and fields from document using PaddleOCR.
    
    Args:
        image_path: Path to preprocessed image
        document_type: Type of document (Aadhaar, PAN, Unknown)
        
    Returns:
        Dictionary with extracted fields
    """
    result = {
        'name': None,
        'dob': None,
        'aadhaar_number': None,
        'pan_number': None,
        'address': None,
        'gender': None,
        'document_type': document_type,
        'full_text': ''
    }
    
    try:
        logger.info(f"Starting PaddleOCR extraction for: {image_path}")
        
        # Get OCR instance
        ocr = get_ocr_instance()
        
        # Run OCR
        ocr_result = ocr.ocr(image_path)
        
        # Extract text from OCR result
        full_text = ""
        if ocr_result and len(ocr_result) > 0:
            for page in ocr_result:
                if page:
                    for line in page:
                        if len(line) >= 2 and len(line[1]) >= 1:
                            text = line[1][0]
                            confidence = line[1][1] if len(line[1]) > 1 else 0
                            full_text += text + "\n"  # Use newline instead of space
                            logger.debug(f"Extracted: {text} (confidence: {confidence:.2f})")
        
        result['full_text'] = full_text.strip()
        logger.info(f"Extracted {len(full_text)} characters")
        logger.info(f"Full text: {full_text[:300]}")
        
        # Extract specific fields based on document type
        if document_type == "Aadhaar":
            result.update(extract_aadhaar_fields(full_text))
        elif document_type == "PAN":
            result.update(extract_pan_fields(full_text))
        else:
            # Try to detect from content
            if is_aadhaar_document(full_text):
                result.update(extract_aadhaar_fields(full_text))
                result['document_type'] = "Aadhaar"
            elif is_pan_document(full_text):
                result.update(extract_pan_fields(full_text))
                result['document_type'] = "PAN"
        
        logger.info(f"Extraction completed: {len([v for v in result.values() if v is not None])} fields extracted")
        
    except Exception as e:
        logger.error(f"Error in PaddleOCR extraction: {str(e)}")
        import traceback
        logger.error(traceback.format_exc())
    
    return result


def extract_aadhaar_fields(text: str) -> Dict:
    """Extract fields from Aadhaar card text."""
    fields = {
        'name': None,
        'dob': None,
        'aadhaar_number': None,
        'address': None,
        'gender': None
    }
    
    # Split by newlines and clean up
    lines = [line.strip() for line in text.split('\n') if line.strip()]
    text_lower = text.lower()
    
    # Extract Aadhaar number (12 digits, possibly with spaces)
    aadhaar_patterns = [
        r'\b(\d{4}\s*\d{4}\s*\d{4})\b',
        r'\b(\d{12})\b'
    ]
    for pattern in aadhaar_patterns:
        match = re.search(pattern, text)
        if match:
            fields['aadhaar_number'] = match.group(1).replace(' ', '')
            break
    
    # Extract DOB - Look for "Year of Birth" pattern specifically
    dob_patterns = [
        r'(?:Year of Birth)[:\s]*(\d{4})',  # "Year of Birth: 1997" or "Year of Birth1997"
        r'\b(\d{4})\b'  # Just 4-digit year (validate later)
    ]
    for pattern in dob_patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            dob_str = match.group(1)
            # If it's just a year, validate it's reasonable (1900-2010)
            if re.match(r'^\d{4}$', dob_str):
                year = int(dob_str)
                if 1900 <= year <= 2010:
                    fields['dob'] = f"{year}"
                    break
            else:
                # It's a full date
                fields['dob'] = normalize_dob(dob_str)
                break
    
    # Extract gender
    gender_patterns = [
        r'\b(MALE|FEMALE|TRANSGENDER)\b',
        r'\b(Male|Female|Transgender)\b'
    ]
    for pattern in gender_patterns:
        match = re.search(pattern, text)
        if match:
            fields['gender'] = match.group(1).capitalize()
            break
    
    # Extract name - Aadhaar structure:
    # Line 0-6: Headers, enrollment no (SKIP)
    # Line 7: " M Anbarasan" or " M.Anbarasan" ← THIS IS THE NAME!
    # Line 8: " S/O Muthu" ← Father's name
    # Line 9+: Address
    
    # STRATEGY: Find the line with " M " or " M." pattern (Male prefix)
    name_found = False
    for i, line in enumerate(lines):
        # Look for pattern: " M Name" or " M.Name" (common in Aadhaar)
        if re.match(r'^\s*[Mm]\.?\s+[A-Z]', line):
            # Extract the name part (after " M " or " M.")
            name_part = re.sub(r'^\s*[Mm]\.?\s+', '', line).strip()
            if name_part and 3 < len(name_part) < 50:
                fields['name'] = name_part
                name_found = True
                break
        
        # Alternative: Find "Father:" or "F/" and take the line BEFORE it
        elif re.search(r'(?:Father|F/|S/O)', line, re.IGNORECASE):
            # Go back 1-2 lines to find the name
            for j in range(max(0, i-2), i):
                candidate = lines[j].strip()
                # Skip headers
                if any(x in candidate.lower() for x in [
                    'unique identification', 'government', 'aadhaar',
                    'enrollment', 'भारत', 'uidai'
                ]):
                    continue
                # Skip if it's too short or just numbers
                if 3 < len(candidate) < 50 and not re.match(r'^\d+$', candidate):
                    # Remove " M " or " M." prefix if present
                    cleaned = re.sub(r'^\s*[Mm]\.?\s+', '', candidate).strip()
                    if cleaned and any(c.isalpha() for c in cleaned):
                        fields['name'] = cleaned
                        name_found = True
                        break
            
            if name_found:
                break
    
    # Fallback: If still no name, find first line with alphabetic chars after line 5
    if not fields['name']:
        for i, line in enumerate(lines[5:15], start=5):  # Check lines 5-15
            # Skip headers and labels
            if any(x in line.lower() for x in [
                'unique identification', 'government', 'aadhaar',
                'enrollment', 'भारत', 'uidai', 'year of birth',
                'male', 'female'
            ]):
                continue
            
            # Skip if starts with S/O, D/O, etc
            if re.match(r'^(s/o|d/o|w/o|c/o|father)', line, re.IGNORECASE):
                continue
            
            # This should be the name
            if 3 < len(line) < 50 and any(c.isalpha() for c in line):
                # Clean up " M " prefix
                cleaned = re.sub(r'^\s*[Mm]\.?\s+', '', line).strip()
                if cleaned:
                    fields['name'] = cleaned
                    break
    
    # Extract address - Lines between father's name and Aadhaar number
    # Typically: S/O ..., Periyakalapet, Pondicherry, PIN
    address_start = None
    address_end = None
    
    for i, line in enumerate(lines):
        # Start after Father's name
        if re.search(r'(?:S/O|Father|D/O|W/O)', line, re.IGNORECASE):
            address_start = i + 1
        
        # Stop at "Your Aadhaar No" or the Aadhaar number line
        if re.search(r'(?:Your Aadhaar No|Aadhaar No)', line, re.IGNORECASE):
            address_end = i
            break
    
    if address_start and address_end and address_start < address_end:
        address_lines = [lines[i] for i in range(address_start, address_end) if lines[i]]
        if address_lines:
            fields['address'] = ', '.join(address_lines)
    
    return fields


def extract_pan_fields(text: str) -> Dict:
    """Extract fields from PAN card text."""
    fields = {
        'name': None,
        'dob': None,
        'pan_number': None,
        'gender': None
    }
    
    # Split by newlines and clean up
    lines = [line.strip() for line in text.split('\n') if line.strip()]
    
    logger.info(f"Processing {len(lines)} lines for PAN extraction")
    for i, line in enumerate(lines):
        logger.info(f"  Line {i}: '{line}'")
    
    # Extract PAN number (5 letters + 4 digits + 1 letter)
    pan_pattern = r'\b([A-Z]{5}[0-9]{4}[A-Z]{1})\b'
    match = re.search(pan_pattern, text)
    if match:
        fields['pan_number'] = match.group(1)
        logger.info(f"✓ PAN Number found: {fields['pan_number']}")
    
    # Extract DOB - look for date patterns
    dob_patterns = [
        r'(\d{2}[-/]\d{2}[-/]\d{4})',  # DD/MM/YYYY or DD-MM-YYYY
        r'(\d{4}-\d{2}-\d{2})'  # YYYY-MM-DD
    ]
    for pattern in dob_patterns:
        match = re.search(pattern, text)
        if match:
            dob_str = match.group(1)
            # Validate it's a reasonable date (year should be 1900-2010)
            try:
                from datetime import datetime
                date_obj = datetime.strptime(dob_str.replace('/', '-'), '%d-%m-%Y')
                if 1900 <= date_obj.year <= 2010:
                    fields['dob'] = normalize_dob(dob_str)
                    logger.info(f"✓ DOB found: {fields['dob']}")
                    break
            except:
                continue
    
    # Extract name - STRATEGY: Find "Name" label, take the line BEFORE it
    # PAN card layout:
    # [NAME]                    ← We want this
    # INCOME TAX DEPARTMENT
    # DOB: 04/01/1997
    # Father's Name: MUTHU
    # A/Name: ANBARASAN M      ← Label is here
    
    name_found = False
    for i, line in enumerate(lines):
        # Look for "Name" label (A/Name or just Name)
        if re.search(r'(/?name)', line, re.IGNORECASE):
            # The actual name is usually 1-2 lines BEFORE this label
            # Go backwards to find it
            for j in range(max(0, i-3), i):
                candidate = lines[j].strip()
                
                # Skip if it's a header or label
                if any(x in candidate.lower() for x in [
                    'income tax', 'govt', 'government', 'india', 'भारत',
                    'permanent account', 'signature', 'father', 'dob',
                    'date of birth', 'name', 'card'
                ]):
                    continue
                
                # Skip if it's a date or PAN number
                if re.match(r'^\d{2}[-/]\d{2}[-/]\d{4}$', candidate):
                    continue
                if re.match(r'^[A-Z]{5}[0-9]{4}[A-Z]{1}$', candidate):
                    continue
                
                # This should be the name!
                if 3 < len(candidate) < 50 and any(c.isalpha() for c in candidate):
                    fields['name'] = candidate
                    name_found = True
                    logger.info(f"✓ Name found (before label at line {i}): {fields['name']}")
                    break
            
            if name_found:
                break
    
    # Fallback: If still no name, take the FIRST line that's not a header
    if not fields['name']:
        for line in lines:
            if any(x in line.lower() for x in [
                'income tax', 'govt', 'government', 'india', 'भारत',
                'permanent account', 'signature', 'father', 'dob',
                'date of birth', 'name', 'card'
            ]):
                continue
            if re.match(r'^\d{2}[-/]\d{2}[-/]\d{4}$', line):
                continue
            if re.match(r'^[A-Z]{5}[0-9]{4}[A-Z]{1}$', line):
                continue
            
            if 3 < len(line) < 50 and any(c.isalpha() for c in line):
                fields['name'] = line
                logger.info(f"✓ Name found (fallback): {fields['name']}")
                break
    
    return fields


def normalize_dob(dob_str: str) -> Optional[str]:
    """Normalize DOB to YYYY-MM-DD format or just YYYY if only year is provided."""
    if not dob_str:
        return None
    
    # If it's just a 4-digit year, return as-is
    if re.match(r'^\d{4}$', dob_str):
        year = int(dob_str)
        if 1900 <= year <= 2010:
            return dob_str  # Return just the year
    
    try:
        parsed_date = date_parser.parse(dob_str, dayfirst=True)
        return parsed_date.strftime('%Y-%m-%d')
    except:
        # Try manual parsing
        for fmt in ['%d-%m-%Y', '%d/%m/%Y', '%m-%d-%Y', '%m/%d/%Y', '%Y-%m-%d']:
            try:
                from datetime import datetime
                parsed_date = datetime.strptime(dob_str, fmt)
                return parsed_date.strftime('%Y-%m-%d')
            except:
                continue
    return None


def is_aadhaar_document(text: str) -> bool:
    """Check if text indicates Aadhaar document."""
    text_lower = text.lower()
    aadhaar_indicators = ['aadhaar', 'uidai', 'unique identification', 'आधार']
    return any(indicator in text_lower for indicator in aadhaar_indicators)


def is_pan_document(text: str) -> bool:
    """Check if text indicates PAN document."""
    text_lower = text.lower()
    pan_indicators = ['income tax', 'permanent account number', 'pan card', 'आयकर']
    return any(indicator in text_lower for indicator in pan_indicators)
