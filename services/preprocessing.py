"""
Image Preprocessing Service
Handles denoising, deskewing, contrast enhancement, and PDF conversion.
"""

import cv2
import numpy as np
from PIL import Image
from pdf2image import convert_from_path
import os
import logging
from typing import List

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/preprocessing.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


def convert_pdf_to_images(pdf_path: str, output_dir: str = "outputs") -> List[str]:
    """
    Convert PDF pages to images.
    
    Args:
        pdf_path: Path to the PDF file
        output_dir: Directory to save converted images
        
    Returns:
        List of paths to converted image files
    """
    try:
        logger.info(f"Converting PDF to images: {pdf_path}")
        
        # Convert PDF to list of PIL images (300 DPI for quality)
        images = convert_from_path(pdf_path, dpi=300)
        
        image_paths = []
        base_name = os.path.splitext(os.path.basename(pdf_path))[0]
        
        for i, image in enumerate(images):
            # Save each page as PNG
            image_path = os.path.join(output_dir, f"{base_name}_page_{i+1}.png")
            image.save(image_path, "PNG")
            image_paths.append(image_path)
            logger.info(f"Saved page {i+1} to {image_path}")
        
        logger.info(f"Successfully converted {len(images)} pages")
        return image_paths
        
    except Exception as e:
        logger.error(f"Error converting PDF to images: {str(e)}")
        raise


def optimize_for_ocr(image: np.ndarray) -> np.ndarray:
    """
    Optimize image for OCR processing.
    
    Args:
        image: Input image as numpy array
        
    Returns:
        Optimized image
    """
    try:
        # Resize if image is too small (ensure minimum 300 DPI equivalent)
        height, width = image.shape[:2]
        min_dimension = 1000
        
        if height < min_dimension or width < min_dimension:
            scale = min_dimension / min(height, width)
            new_width = int(width * scale)
            new_height = int(height * scale)
            image = cv2.resize(image, (new_width, new_height), interpolation=cv2.INTER_CUBIC)
            logger.info(f"Resized image from {width}x{height} to {new_width}x{new_height}")
        
        # Apply bilateral filter for edge preservation while denoising
        image = cv2.bilateralFilter(image, 9, 75, 75)
        
        # Enhance contrast using CLAHE
        if len(image.shape) == 3:
            # Convert to LAB color space
            lab = cv2.cvtColor(image, cv2.COLOR_BGR2LAB)
            l_channel, a, b = cv2.split(lab)
            
            # Apply CLAHE to L-channel
            clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
            cl = clahe.apply(l_channel)
            
            # Merge back and convert to BGR
            limg = cv2.merge((cl, a, b))
            image = cv2.cvtColor(limg, cv2.COLOR_LAB2BGR)
        else:
            # Grayscale image
            clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
            image = clahe.apply(image)
        
        logger.info("Image optimization completed")
        return image
        
    except Exception as e:
        logger.error(f"Error optimizing image: {str(e)}")
        return image


def deskew_image(image: np.ndarray) -> np.ndarray:
    """
    Detect and correct image skew.
    
    Args:
        image: Input image
        
    Returns:
        Deskewed image
    """
    try:
        # Convert to grayscale if needed
        if len(image.shape) == 3:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        else:
            gray = image.copy()
        
        # Apply thresholding
        thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]
        
        # Find minimum area bounding rectangle
        coords = np.column_stack(np.where(thresh > 0))
        if len(coords) == 0:
            return image
        
        angle = cv2.minAreaRect(coords)[-1]
        
        # Adjust angle
        if angle < -45:
            angle = -(90 + angle)
        else:
            angle = -angle
        
        # Only correct if angle is significant
        if abs(angle) > 0.5:
            (h, w) = image.shape[:2]
            center = (w // 2, h // 2)
            M = cv2.getRotationMatrix2D(center, angle, 1.0)
            rotated = cv2.warpAffine(image, M, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
            logger.info(f"Deskewed image by angle: {angle:.2f} degrees")
            return rotated
        
        return image
        
    except Exception as e:
        logger.error(f"Error deskewing image: {str(e)}")
        return image


def preprocess_image(image_path: str, output_dir: str = "outputs") -> str:
    """
    Complete image preprocessing pipeline.
    
    Args:
        image_path: Path to input image
        output_dir: Directory to save preprocessed image
        
    Returns:
        Path to preprocessed image
    """
    try:
        logger.info(f"Starting preprocessing for: {image_path}")
        
        # Read image
        image = cv2.imread(image_path)
        if image is None:
            raise ValueError(f"Could not read image: {image_path}")
        
        # Step 1: Denoise
        image = cv2.fastNlMeansDenoisingColored(image, None, 10, 10, 7, 21)
        logger.info("Applied denoising")
        
        # Step 2: Optimize for OCR
        image = optimize_for_ocr(image)
        
        # Step 3: Deskew
        image = deskew_image(image)
        
        # Step 4: Save preprocessed image
        base_name = os.path.splitext(os.path.basename(image_path))[0]
        output_path = os.path.join(output_dir, f"{base_name}_preprocessed.png")
        
        cv2.imwrite(output_path, image)
        logger.info(f"Preprocessed image saved to: {output_path}")
        
        return output_path
        
    except Exception as e:
        logger.error(f"Error in preprocessing pipeline: {str(e)}")
        raise
