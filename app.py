from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
import os
from datetime import datetime
from database import *
from helpers import *

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'dev-secret-key-change-in-production')
app.config['UPLOAD_FOLDER'] = 'static/uploads'
app.config['MAX_CONTENT_LENGTH'] = 5 * 1024 * 1024  # 5MB max upload

# Ensure directories exist
os.makedirs('static/uploads/complaints', exist_ok=True)
os.makedirs('instance', exist_ok=True)

# ============ TEMPLATE FILTERS ============

@app.template_filter('status_color')
def status_color(status):
    """Return CSS class for status badge"""
    colors = {
        'pending': 'yellow',
        'in_progress': 'blue',
        'resolved': 'green',
        'closed': 'gray'
    }
    return colors.get(status, 'gray')

@app.template_filter('format_datetime')
def format_datetime(value):
    """Format datetime for display"""
    if value:
        try:
            return datetime.strptime(value, '%Y-%m-%d %H:%M:%S').strftime('%d %b %Y, %I:%M %p')
        except:
            return str(value)
    return 'N/A'

@app.template_filter('file_exists')
def file_exists(path):
    """Check if file exists"""
    if path and os.path.exists(path):
        return True
    return False

# ============ AUTHENTICATION ROUTES ============

@app.route('/')
def index():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        
        user = get_user_by_email(email)
        
        if user and verify_password(password, user['password']):
            session.clear()
            session['user_id'] = user['id']
            session['user_name'] = user['name']
            session['user_role'] = user['role']
            session.permanent = True
            
            flash(f'Welcome back, {user["name"]}!', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid email or password!', 'danger')
    
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')
        
        # Validation
        errors = []
        if not name or len(name) < 2:
            errors.append("Name must be at least 2 characters")
        if not email or '@' not in email:
            errors.append("Valid email is required")
        if len(password) < 6:
            errors.append("Password must be at least 6 characters")
        if password != confirm_password:
            errors.append("Passwords do not match")
        
        if get_user_by_email(email):
            errors.append("Email already registered")
        
        if errors:
            for error in errors:
                flash(error, 'danger')
            return redirect(url_for('register'))
        
        hashed_password = hash_password(password)
        create_user(name, email, hashed_password, 'student')
        
        flash('Registration successful! Please login.', 'success')
        return redirect(url_for('login'))
    
    return render_template('register.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('Logged out successfully!', 'success')
    return redirect(url_for('login'))

# ============ DASHBOARD ROUTER ============

@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    role = session['user_role']
    
    if role == 'student':
        return redirect(url_for('student_dashboard'))
    elif role == 'staff':
        return redirect(url_for('staff_dashboard'))
    elif role == 'admin':
        return redirect(url_for('admin_dashboard'))
    
    flash('Invalid user role', 'danger')
    return redirect(url_for('logout'))

# ============ STUDENT ROUTES ============

@app.route('/student/dashboard')
def student_dashboard():
    if 'user_id' not in session or session['user_role'] != 'student':
        flash('Access denied', 'danger')
        return redirect(url_for('dashboard'))
    
    complaints = get_complaints_by_student(session['user_id'])
    notifications = get_notifications(session['user_id'], unread_only=True)
    
    return render_template('student/dashboard.html', 
                         complaints=complaints, 
                         notifications=notifications)

@app.route('/student/new_complaint', methods=['GET', 'POST'])
def new_complaint():
    if 'user_id' not in session or session['user_role'] != 'student':
        return redirect(url_for('login'))
    
    # Rate limiting check
    if not complaint_limiter.is_allowed(session['user_id']):
        flash('Rate limit exceeded. Maximum 5 complaints per hour.', 'danger')
        return redirect(url_for('student_dashboard'))
    
    if request.method == 'POST':
        title = request.form.get('title', '').strip()
        description = request.form.get('description', '').strip()
        category = request.form.get('category', '')
        
        # Validate input
        validation_errors = validate_complaint_input(title, description, category)
        if validation_errors:
            for error in validation_errors:
                flash(error, 'danger')
            return redirect(url_for('new_complaint'))
        
        # Validate image
        image = request.files.get('image')
        is_valid, message = validate_image(image)
        if not is_valid:
            flash(message, 'danger')
            return redirect(url_for('new_complaint'))
        
        # Create complaint with temp path first
        complaint_id = create_complaint(
            session['user_id'], 
            sanitize_input(title), 
            sanitize_input(description), 
            category, 
            'temp'
        )
        
        # Save image with correct complaint_id
        final_path = save_image(image, complaint_id, 'initial')
        with get_db() as conn:
            conn.execute("UPDATE complaints SET initial_image = ? WHERE id = ?", (final_path, complaint_id))
            conn.commit()
        
        # Add initial remark
        add_remark(complaint_id, session['user_id'], f"Complaint raised: {title}")
        
        # Notify admin (user_id = 1 is typically admin)
        create_notification(1, complaint_id, "New Complaint", 
                          f"Student {session['user_name']} raised complaint #{complaint_id}")
        
        flash(f'Complaint #{complaint_id} submitted successfully!', 'success')
        return redirect(url_for('student_dashboard'))
    
    return render_template('student/new_complaint.html')

@app.route('/student/track/<int:complaint_id>')
def track_complaint(complaint_id):
    if 'user_id' not in session or session['user_role'] != 'student':
        return redirect(url_for('login'))
    
    complaint = get_complaint_by_id(complaint_id)
    
    if not complaint:
        flash('Complaint not found', 'danger')
        return redirect(url_for('student_dashboard'))
    
    if complaint['student_id'] != session['user_id']:
        flash('Access denied', 'danger')
        return redirect(url_for('student_dashboard'))
    
    remarks = get_remarks(complaint_id)
    
    # Get feedback if complaint is closed
    feedback = None
    if complaint['status'] == 'closed':
        with get_db() as conn:
            feedback = conn.execute(
                "SELECT * FROM feedback WHERE complaint_id = ?", (complaint_id,)
            ).fetchone()
    
    return render_template('student/track_complaint.html', 
                         complaint=complaint, remarks=remarks, feedback=feedback)

@app.route('/student/confirm/<int:complaint_id>', methods=['POST'])
def confirm_resolution(complaint_id):
    if 'user_id' not in session or session['user_role'] != 'student':
        return redirect(url_for('login'))
    
    complaint = get_complaint_by_id(complaint_id)
    
    if not complaint or complaint['student_id'] != session['user_id']:
        flash('Access denied', 'danger')
        return redirect(url_for('student_dashboard'))
    
    if complaint['status'] != 'resolved':
        flash('Complaint is not in resolved state', 'danger')
        return redirect(url_for('track_complaint', complaint_id=complaint_id))
    
    action = request.form.get('action')
    
    if action == 'confirm':
        rating = request.form.get('rating')
        if not rating or not rating.isdigit() or int(rating) < 1 or int(rating) > 5:
            flash('Please provide a valid rating (1-5 stars)', 'danger')
            return redirect(url_for('track_complaint', complaint_id=complaint_id))
        
        comment = request.form.get('comment', '').strip()
        close_complaint(complaint_id, int(rating), sanitize_input(comment), session['user_id'])
        
        # Notify staff
        if complaint['staff_id']:
            create_notification(complaint['staff_id'], complaint_id, "Complaint Closed",
                              f"Student confirmed resolution with {rating}/5 stars")
        
        flash('Thank you for your feedback! Complaint closed.', 'success')
        
    elif action == 'reject':
        image = request.files.get('rejection_image')
        if not image or image.filename == '':
            flash('Please upload proof image showing why the issue persists!', 'danger')
            return redirect(url_for('track_complaint', complaint_id=complaint_id))
        
        is_valid, message = validate_image(image)
        if not is_valid:
            flash(message, 'danger')
            return redirect(url_for('track_complaint', complaint_id=complaint_id))
        
        # Save rejection image
        image_path = save_image(image, complaint_id, 'rejection')
        update_rejection_image(complaint_id, image_path, session['user_id'])
        
        # Add remark
        add_remark(complaint_id, session['user_id'], "Rejected resolution - issue persists")
        
        # Notify staff
        if complaint['staff_id']:
            create_notification(complaint['staff_id'], complaint_id, "Resolution Rejected",
                              "Student rejected your resolution. New rejection proof attached.")
        
        flash('Resolution rejected. Complaint moved back to In Progress.', 'warning')
    
    return redirect(url_for('track_complaint', complaint_id=complaint_id))

# ============ STAFF ROUTES ============

@app.route('/staff/dashboard')
def staff_dashboard():
    if 'user_id' not in session or session['user_role'] != 'staff':
        flash('Access denied', 'danger')
        return redirect(url_for('dashboard'))
    
    complaints = get_complaints_by_staff(session['user_id'])
    notifications = get_notifications(session['user_id'], unread_only=True)
    
    # Statistics for staff
    total = len(complaints)
    in_progress = len([c for c in complaints if c['status'] == 'in_progress'])
    resolved = len([c for c in complaints if c['status'] == 'resolved'])
    
    return render_template('staff/dashboard.html', 
                         complaints=complaints, 
                         notifications=notifications,
                         total=total, in_progress=in_progress, resolved=resolved)

@app.route('/staff/update/<int:complaint_id>', methods=['GET', 'POST'])
def update_complaint(complaint_id):
    if 'user_id' not in session or session['user_role'] != 'staff':
        return redirect(url_for('login'))
    
    complaint = get_complaint_by_id(complaint_id)
    
    if not complaint or complaint['staff_id'] != session['user_id']:
        flash('Complaint not assigned to you', 'danger')
        return redirect(url_for('staff_dashboard'))
    
    # Rate limiting for staff
    if not status_limiter.is_allowed(session['user_id']):
        flash('Rate limit exceeded. Maximum 20 status updates per hour.', 'danger')
        return redirect(url_for('staff_dashboard'))
    
    if request.method == 'POST':
        new_status = request.form.get('status')
        remark = request.form.get('remark', '').strip()
        
        current_status = complaint['status']
        
        # Validate state transition
        allowed_transitions = {
            'pending': ['in_progress'],
            'in_progress': ['resolved'],
            'resolved': []  # Staff cannot change resolved - student must confirm
        }
        
        if new_status not in allowed_transitions.get(current_status, []):
            flash(f'Invalid status change from {current_status} to {new_status}', 'danger')
            return redirect(request.url)
        
        # If marking resolved, require resolution image
        if new_status == 'resolved':
            image = request.files.get('resolution_image')
            if not image or image.filename == '':
                flash('Resolution proof image is required!', 'danger')
                return redirect(request.url)
            
            is_valid, message = validate_image(image)
            if not is_valid:
                flash(message, 'danger')
                return redirect(request.url)
            
            # Save image
            image_path = save_image(image, complaint_id, 'resolution')
            update_resolution_image(complaint_id, image_path, session['user_id'], remark)
            update_complaint_status(complaint_id, 'resolved', remark, session['user_id'])
            
            # Notify student
            create_notification(complaint['student_id'], complaint_id, "Complaint Resolved",
                              f"Complaint #{complaint_id} has been marked as resolved. Please confirm.")
            
            flash('Complaint marked as resolved! Student will now confirm.', 'success')
            
        elif new_status == 'in_progress':
            update_complaint_status(complaint_id, 'in_progress', remark, session['user_id'])
            flash('Complaint marked as In Progress', 'success')
        
        return redirect(url_for('staff_dashboard'))
    
    remarks = get_remarks(complaint_id)
    return render_template('staff/update_complaint.html', 
                         complaint=complaint, remarks=remarks)

# ============ ADMIN ROUTES ============

@app.route('/admin/dashboard')
def admin_dashboard():
    if 'user_id' not in session or session['user_role'] != 'admin':
        flash('Access denied', 'danger')
        return redirect(url_for('dashboard'))
    
    stats = get_complaint_stats()
    complaints = get_all_complaints(limit=10)
    pending_count = get_pending_complaints_count()
    
    return render_template('admin/dashboard.html', 
                         stats=stats, 
                         complaints=complaints,
                         pending_count=pending_count)

@app.route('/admin/assign/<int:complaint_id>', methods=['GET', 'POST'])
def assign_complaint_route(complaint_id):
    if 'user_id' not in session or session['user_role'] != 'admin':
        return redirect(url_for('login'))
    
    complaint = get_complaint_by_id(complaint_id)
    
    if not complaint:
        flash('Complaint not found', 'danger')
        return redirect(url_for('admin_dashboard'))
    
    if complaint['status'] != 'pending':
        flash('Only pending complaints can be assigned', 'danger')
        return redirect(url_for('admin_dashboard'))
    
    staff_list = get_all_staff()
    
    if request.method == 'POST':
        staff_id = request.form.get('staff_id')
        
        # Validate staff exists
        staff = get_user_by_id(staff_id)
        if not staff or staff['role'] != 'staff':
            flash('Invalid staff member selected', 'danger')
            return redirect(request.url)
        
        assign_complaint(complaint_id, staff_id, session['user_id'])
        
        flash(f'Complaint #{complaint_id} assigned to {staff["name"]}', 'success')
        return redirect(url_for('admin_dashboard'))
    
    return render_template('admin/assign_complaint.html', 
                         complaint=complaint, staff_list=staff_list)

@app.route('/admin/manage_users')
def manage_users():
    if 'user_id' not in session or session['user_role'] != 'admin':
        return redirect(url_for('login'))
    
    users = get_all_users()
    return render_template('admin/manage_users.html', users=users)

@app.route('/admin/change_role/<int:user_id>', methods=['POST'])
def change_role(user_id):
    if 'user_id' not in session or session['user_role'] != 'admin':
        flash('Unauthorized', 'danger')
        return redirect(url_for('manage_users'))
    
    new_role = request.form.get('role')
    if new_role not in ['student', 'staff']:
        flash('Invalid role', 'danger')
        return redirect(url_for('manage_users'))
    
    # Prevent changing own role
    if user_id == session['user_id']:
        flash('You cannot change your own role', 'danger')
        return redirect(url_for('manage_users'))
    
    update_user_role(user_id, new_role)
    flash(f'User role updated to {new_role}', 'success')
    return redirect(url_for('manage_users'))

@app.route('/admin/delete_user/<int:user_id>', methods=['POST'])
def delete_user_route(user_id):
    if 'user_id' not in session or session['user_role'] != 'admin':
        flash('Unauthorized', 'danger')
        return redirect(url_for('manage_users'))
    
    if user_id == session['user_id']:
        flash('You cannot delete yourself', 'danger')
        return redirect(url_for('manage_users'))
    
    delete_user(user_id)
    flash('User deleted successfully', 'success')
    return redirect(url_for('manage_users'))

@app.route('/admin/reports')
def reports():
    if 'user_id' not in session or session['user_role'] != 'admin':
        return redirect(url_for('login'))
    
    category_stats = get_category_stats()
    staff_performance = get_staff_performance()
    stats = get_complaint_stats()
    
    return render_template('admin/reports.html', 
                         category_stats=category_stats,
                         staff_performance=staff_performance,
                         stats=stats)

@app.route('/admin/unassigned')
def unassigned_complaints():
    if 'user_id' not in session or session['user_role'] != 'admin':
        return redirect(url_for('login'))
    
    complaints = get_unassigned_complaints()
    return render_template('admin/unassigned.html', complaints=complaints)

# ============ AJAX / API ROUTES ============

@app.route('/api/notifications/mark_read/<int:notification_id>', methods=['POST'])
def mark_notification_read_route(notification_id):
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    mark_notification_read(notification_id)
    return jsonify({'success': True})

@app.route('/api/notifications/count')
def notification_count():
    if 'user_id' not in session:
        return jsonify({'count': 0})
    
    notifications = get_notifications(session['user_id'], unread_only=True)
    return jsonify({'count': len(notifications)})

# ============ ERROR HANDLERS ============

@app.errorhandler(404)
def page_not_found(e):
    return render_template('404.html'), 404

@app.errorhandler(500)
def internal_server_error(e):
    return render_template('500.html'), 500

@app.errorhandler(413)
def too_large(e):
    flash('File too large. Maximum size is 5MB.', 'danger')
    return redirect(request.url)

# ============ RUN APP ============

if __name__ == '__main__':
    app.run(debug=True, host='127.0.0.1', port=5000)
