// Global Variables
let selectedFile = null;

// DOM Elements
const dropZone = document.getElementById('drop-zone');
const fileInput = document.getElementById('file-input');
const filePickerBtn = document.getElementById('file-picker-btn');
const previewContainer = document.getElementById('preview-container');
const previewContent = document.getElementById('preview-content');
const fileName = document.getElementById('file-name');
const fileSize = document.getElementById('file-size');
const processBtn = document.getElementById('process-btn');
const clearBtn = document.getElementById('clear-btn');
const loadingSection = document.getElementById('loading-section');
const resultsSection = document.getElementById('results-section');
const errorSection = document.getElementById('error-section');

// Event Listeners
dropZone.addEventListener('dragover', handleDragOver);
dropZone.addEventListener('dragleave', handleDragLeave);
dropZone.addEventListener('drop', handleDrop);
filePickerBtn.addEventListener('click', () => fileInput.click());
fileInput.addEventListener('change', handleFileSelect);
processBtn.addEventListener('click', processDocument);
clearBtn.addEventListener('click', clearAll);
document.getElementById('copy-json-btn').addEventListener('click', copyJSON);

// Drag and Drop Handlers
function handleDragOver(e) {
    e.preventDefault();
    e.stopPropagation();
    dropZone.classList.add('drag-over');
}

function handleDragLeave(e) {
    e.preventDefault();
    e.stopPropagation();
    dropZone.classList.remove('drag-over');
}

function handleDrop(e) {
    e.preventDefault();
    e.stopPropagation();
    dropZone.classList.remove('drag-over');
    
    const files = e.dataTransfer.files;
    if (files.length > 0) {
        handleFile(files[0]);
    }
}

// File Selection Handler
function handleFileSelect(e) {
    const files = e.target.files;
    if (files.length > 0) {
        handleFile(files[0]);
    }
}

// File Handler
function handleFile(file) {
    // Validate file type
    const allowedTypes = ['image/jpeg', 'image/jpg', 'image/png', 'application/pdf'];
    if (!allowedTypes.includes(file.type)) {
        showError('Invalid file type. Please upload JPG, JPEG, PNG, or PDF files.');
        return;
    }
    
    // Validate file size (10MB max)
    const maxSize = 10 * 1024 * 1024;
    if (file.size > maxSize) {
        showError('File too large. Maximum size is 10MB.');
        return;
    }
    
    selectedFile = file;
    displayPreview(file);
    processBtn.disabled = false;
    clearBtn.classList.remove('hidden');
    hideError();
    hideResults();
}

// Display File Preview
function displayPreview(file) {
    previewContainer.classList.remove('hidden');
    fileName.textContent = file.name;
    fileSize.textContent = formatFileSize(file.size);
    
    const reader = new FileReader();
    
    reader.onload = function(e) {
        if (file.type.startsWith('image/')) {
            previewContent.innerHTML = `<img src="${e.target.result}" alt="Document Preview">`;
        } else if (file.type === 'application/pdf') {
            previewContent.innerHTML = `<iframe src="${e.target.result}" width="100%" height="500px"></iframe>`;
        }
    };
    
    reader.readAsDataURL(file);
}

// Format File Size
function formatFileSize(bytes) {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return Math.round(bytes / Math.pow(k, i) * 100) / 100 + ' ' + sizes[i];
}

// Process Document
async function processDocument() {
    if (!selectedFile) {
        showError('Please select a file first.');
        return;
    }
    
    // Show loading
    showLoading();
    hideError();
    hideResults();
    
    try {
        const formData = new FormData();
        formData.append('file', selectedFile);
        
        const response = await fetch('/upload', {
            method: 'POST',
            body: formData
        });
        
        if (!response.ok) {
            const errorData = await response.json();
            throw new Error(errorData.detail || 'Failed to process document');
        }
        
        const result = await response.json();
        displayResults(result);
        
    } catch (error) {
        console.error('Error processing document:', error);
        showError(error.message || 'An error occurred while processing the document.');
    } finally {
        hideLoading();
    }
}

// Display Results
function displayResults(result) {
    resultsSection.classList.remove('hidden');
    
    // Display document type
    document.getElementById('document-type').textContent = result.document_type || 'Unknown';
    
    // Display confidence scores
    displayConfidenceScores(result.confidence);
    
    // Display extracted fields
    displayExtractedFields(result.fields);
    
    // Display JSON output
    document.getElementById('json-output').textContent = JSON.stringify(result, null, 2);
}

// Display Confidence Scores
function displayConfidenceScores(confidence) {
    const container = document.getElementById('confidence-scores');
    container.innerHTML = '';
    
    const fieldLabels = {
        name: 'Name',
        dob: 'Date of Birth',
        aadhaar_number: 'Aadhaar Number',
        pan_number: 'PAN Number',
        address: 'Address',
        gender: 'Gender'
    };
    
    for (const [field, score] of Object.entries(confidence)) {
        const percentage = score * 100;
        const confidenceItem = document.createElement('div');
        confidenceItem.className = 'confidence-item';
        
        confidenceItem.innerHTML = `
            <div class="confidence-label">${fieldLabels[field] || field}</div>
            <div class="confidence-bar">
                <div class="confidence-fill" style="width: ${percentage}%"></div>
            </div>
            <div class="confidence-value">${(score * 100).toFixed(0)}%</div>
        `;
        
        container.appendChild(confidenceItem);
    }
}

// Display Extracted Fields
function displayExtractedFields(fields) {
    const container = document.getElementById('extracted-fields');
    container.innerHTML = '';
    
    const fieldLabels = {
        name: 'Name',
        dob: 'Date of Birth',
        aadhaar_number: 'Aadhaar Number',
        pan_number: 'PAN Number',
        address: 'Address',
        gender: 'Gender'
    };
    
    for (const [field, value] of Object.entries(fields)) {
        const fieldItem = document.createElement('div');
        fieldItem.className = 'field-item';
        
        const displayValue = value || 'Not available';
        const valueClass = value ? 'field-value' : 'field-value null';
        
        fieldItem.innerHTML = `
            <div class="field-label">${fieldLabels[field] || field}</div>
            <div class="${valueClass}">${displayValue}</div>
        `;
        
        container.appendChild(fieldItem);
    }
}

// Copy JSON to Clipboard
function copyJSON() {
    const jsonOutput = document.getElementById('json-output').textContent;
    navigator.clipboard.writeText(jsonOutput).then(() => {
        const btn = document.getElementById('copy-json-btn');
        btn.textContent = 'Copied!';
        setTimeout(() => {
            btn.textContent = 'Copy JSON';
        }, 2000);
    });
}

// Show/Hide Elements
function showLoading() {
    loadingSection.classList.remove('hidden');
}

function hideLoading() {
    loadingSection.classList.add('hidden');
}

function showResults() {
    resultsSection.classList.remove('hidden');
}

function hideResults() {
    resultsSection.classList.add('hidden');
}

function showError(message) {
    errorSection.classList.remove('hidden');
    document.getElementById('error-text').textContent = message;
}

function hideError() {
    errorSection.classList.add('hidden');
}

// Clear All
function clearAll() {
    selectedFile = null;
    fileInput.value = '';
    previewContainer.classList.add('hidden');
    previewContent.innerHTML = '';
    processBtn.disabled = true;
    clearBtn.classList.add('hidden');
    hideResults();
    hideError();
}

// Initialize
document.addEventListener('DOMContentLoaded', function() {
    console.log('AI Document Processing System loaded');
});
