import os
import hashlib
import secrets
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
from PIL import Image
import re

# ============ PASSWORD HANDLING ============

def hash_password(password):
    """Hash password using werkzeug (industry standard)"""
    return generate_password_hash(password, method='scrypt')

def verify_password(password, password_hash):
    """Verify password against hash"""
    return check_password_hash(password_hash, password)

# ============ IMAGE VALIDATION ============

ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg'}
MAX_FILE_SIZE = 5 * 1024 * 1024  # 5MB
MIN_DIMENSION = 640  # Minimum width/height in pixels
MAX_DIMENSION = 4096  # Maximum width/height in pixels

def allowed_file(filename):
    """Check if file extension is allowed"""
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def validate_image(file):
    """
    Comprehensive image validation
    Returns: (is_valid, error_message)
    """
    # Check if file exists
    if not file or file.filename == '':
        return False, "No file selected"
    
    # Check file extension
    if not allowed_file(file.filename):
        return False, "Only JPG, JPEG, and PNG files are allowed"
    
    # Check file size
    file.seek(0, os.SEEK_END)
    size = file.tell()
    file.seek(0)
    
    if size > MAX_FILE_SIZE:
        return False, f"File size exceeds {MAX_FILE_SIZE//(1024*1024)}MB limit"
    
    if size < 1024:  # Less than 1KB
        return False, "File is too small. Please upload a valid image."
    
    # Validate image content using PIL
    try:
        img = Image.open(file)
        
        # Check dimensions
        width, height = img.size
        if width < MIN_DIMENSION or height < MIN_DIMENSION:
            return False, f"Image dimensions must be at least {MIN_DIMENSION}x{MIN_DIMENSION} pixels"
        
        if width > MAX_DIMENSION or height > MAX_DIMENSION:
            return False, f"Image dimensions cannot exceed {MAX_DIMENSION}x{MAX_DIMENSION} pixels"
        
        # Check aspect ratio (not too extreme)
        aspect = width / height
        if aspect < 0.25 or aspect > 4:
            return False, "Image aspect ratio is too extreme. Please upload a normal photo."
        
        # Reset file pointer for saving
        file.seek(0)
        return True, "Valid"
        
    except Exception as e:
        return False, "File is corrupted or not a valid image"

def save_image(file, complaint_id, image_type):
    """
    Save image with proper naming convention
    image_type: 'initial', 'resolution', 'rejection'
    Returns: relative path to saved image
    """
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    random_suffix = secrets.token_hex(4)
    extension = file.filename.rsplit('.', 1)[1].lower()
    
    filename = f"{image_type}_{timestamp}_{random_suffix}.{extension}"
    
    # Create directory if it doesn't exist
    upload_dir = os.path.join('static', 'uploads', 'complaints', str(complaint_id))
    os.makedirs(upload_dir, exist_ok=True)
    
    filepath = os.path.join(upload_dir, filename)
    file.save(filepath)
    
    # Create thumbnail (200x200)
    try:
        img = Image.open(filepath)
        img.thumbnail((200, 200))
        thumb_filename = f"thumb_{filename}"
        thumb_path = os.path.join(upload_dir, thumb_filename)
        img.save(thumb_path)
    except Exception as e:
        print(f"Thumbnail generation failed: {e}")
    
    # Return relative path for database
    return os.path.join('static', 'uploads', 'complaints', str(complaint_id), filename).replace('\\', '/')

def get_thumbnail_path(image_path):
    """Get thumbnail path from original image path"""
    if not image_path:
        return None
    dirname = os.path.dirname(image_path)
    filename = os.path.basename(image_path)
    thumb_path = os.path.join(dirname, f"thumb_{filename}")
    if os.path.exists(thumb_path):
        return thumb_path
    return image_path

# ============ VALIDATION FUNCTIONS ============

def validate_complaint_input(title, description, category):
    """Validate complaint form input"""
    errors = []
    
    if not title or len(title.strip()) < 5:
        errors.append("Title must be at least 5 characters")
    
    if not description or len(description.strip()) < 20:
        errors.append("Description must be at least 20 characters")
    
    valid_categories = ['Academic', 'Hostel', 'Transport', 'Canteen', 'Other']
    if category not in valid_categories:
        errors.append("Invalid category selected")
    
    return errors

def sanitize_input(text):
    """Basic XSS prevention - escape HTML"""
    if not text:
        return ""
    # Replace HTML special characters
    html_escape_table = {
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#39;",
    }
    return "".join(html_escape_table.get(c, c) for c in text)

# ============ RATE LIMITING (Simple in-memory) ============

class RateLimiter:
    """Simple in-memory rate limiter for demo"""
    def __init__(self, max_requests, time_window):
        self.max_requests = max_requests
        self.time_window = time_window  # seconds
        self.requests = {}  # user_id -> list of timestamps
    
    def is_allowed(self, user_id):
        import time
        now = time.time()
        
        if user_id not in self.requests:
            self.requests[user_id] = []
        
        # Remove old requests
        self.requests[user_id] = [t for t in self.requests[user_id] if now - t < self.time_window]
        
        # Check limit
        if len(self.requests[user_id]) >= self.max_requests:
            return False
        
        # Add current request
        self.requests[user_id].append(now)
        return True

# Create rate limiters
complaint_limiter = RateLimiter(max_requests=5, time_window=3600)  # 5 per hour
status_limiter = RateLimiter(max_requests=20, time_window=3600)   # 20 per hour
