# 🎓 CampusCare - Digital Complaint Management System

A complete, production-ready web application for managing college campus complaints with role-based access, state machine logic, image validation, and complete audit trails.

## 📋 Project Overview

This system digitizes the complaint management process on a college campus, replacing verbal communication and paper applications with a transparent, accountable online system.

**Core Features:**
- ✅ Three roles: Student, Staff, Admin
- ✅ Complaint lifecycle with state machine (Pending → In Progress → Resolved → Closed)
- ✅ Image-based validation at 3 critical points
- ✅ Complete audit trail for accountability
- ✅ Real-time status tracking
- ✅ Staff performance analytics
- ✅ Rate limiting to prevent abuse

## 🛠️ Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend | HTML5, CSS3, Vanilla JavaScript, Tailwind CSS |
| Backend | Python 3.8+, Flask 2.3 |
| Database | SQLite 3 (file-based) |
| Security | Werkzeug (password hashing), sessions |

## 📁 Project Structure

```
complaint_system/
├── app.py                    # Main Flask application
├── database.py               # Database operations
├── helpers.py                # Image validation, hashing, utilities
├── seed.py                   # Database initialization
├── requirements.txt          # Python dependencies
│
├── templates/                # Jinja2 templates
│   ├── base.html            # Base layout
│   ├── login.html
│   ├── register.html
│   ├── student/
│   │   ├── dashboard.html
│   │   ├── new_complaint.html
│   │   └── track_complaint.html
│   ├── staff/
│   │   ├── dashboard.html
│   │   └── update_complaint.html
│   ├── admin/
│   │   ├── dashboard.html
│   │   ├── assign_complaint.html
│   │   ├── manage_users.html
│   │   ├── reports.html
│   │   └── unassigned.html
│   ├── 404.html
│   └── 500.html
│
├── static/
│   ├── css/
│   ├── js/
│   └── uploads/complaints/   # User-uploaded images
│
├── instance/
│   └── complaints.db         # SQLite database (auto-created)
│
└── README.md                 # This file
```

## 🚀 Quick Start

### Prerequisites
- Python 3.8 or higher
- pip package manager
- Windows/Linux/macOS

### Installation Steps

1. **Navigate to project directory**
   ```bash
   cd complaint_system
   ```

2. **Create and activate virtual environment (recommended)**
   ```bash
   # Windows
   python -m venv venv
   venv\Scripts\activate
   
   # Linux/macOS
   python3 -m venv venv
   source venv/bin/activate
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Initialize database with sample data**
   ```bash
   python seed.py
   ```

5. **Start the application**
   ```bash
   python app.py
   ```

6. **Open in browser**
   ```
   http://localhost:5000
   ```

## 📝 Demo Credentials

| Role | Email | Password |
|------|-------|----------|
| **Admin** | admin@college.edu | password123 |
| **Staff** | staff1@college.edu | password123 |
| **Student** | student1@college.edu | password123 |

## 📘 Core Concepts (For VIVA Preparation)

### State Machine Architecture

```
Complaint Lifecycle:
PENDING → IN_PROGRESS → RESOLVED → CLOSED
                ↑              │
                └──────────────┘ (student rejects)
```

**State Transitions:**

| Current | New | Who | Requirements | Proof |
|---------|-----|-----|--------------|-------|
| — | PENDING | Student | Title >5 chars, Desc >20 chars | Initial image ✓ |
| PENDING | IN_PROGRESS | Admin | Assign staff | Assignment record |
| IN_PROGRESS | RESOLVED | Staff | Upload resolution | Resolution image ✓ |
| RESOLVED | CLOSED | Student | Confirm resolution | Rating 1-5 ✓ |
| RESOLVED | IN_PROGRESS | Student | Reject with proof | Rejection image ✓ |

**Key Rule:** RESOLVED cannot go directly to PENDING because the staff is still assigned. The correct flow is RESOLVED → IN_PROGRESS (keeping staff responsible).

### Image Validation

Enforced at 3 critical points:

1. **Initial Complaint** - Student must provide proof of issue
2. **Resolution** - Staff must show proof of resolution
3. **Rejection** - Student must show proof issue persists

**Validation Rules:**
- Only PNG, JPG, JPEG allowed
- Min: 640×640px | Max: 4096×4096px
- Max file size: 5MB
- Aspect ratio: 0.25 to 4.0
- Automatically generates thumbnails

### Audit Trail

Every status change records:
- **Who:** User ID + Role
- **When:** Timestamp (with milliseconds)
- **Why:** Remark/comment text
- **Evidence:** Image path (if applicable)

Example audit log entry:
```
User: john_staff (ID: 3, Role: staff)
Time: 2024-04-30 14:32:15
From: in_progress → To: resolved
Remark: "Issue fixed. WiFi router restarted."
Image: static/uploads/complaints/12/resolution_20240430_143215_abc123.jpg
```

## 🔐 Security Features

| Feature | Implementation |
|---------|-----------------|
| **Password Hashing** | Werkzeug `scrypt` (industry standard) |
| **Sessions** | Flask secure session cookies |
| **XSS Prevention** | HTML escaping in `sanitize_input()` |
| **CSRF Protection** | Flask default (add if scaling) |
| **SQL Injection** | Parameterized queries with `?` placeholders |
| **Rate Limiting** | In-memory limiter (5 complaints/hour per user) |
| **File Validation** | Size, type, dimensions, content check |

## 📊 Database Schema

### Users Table
```sql
id (PK) | name | email | password_hash | role | created_at
```

### Complaints Table
```sql
id (PK) | student_id (FK) | staff_id (FK) | title | description | 
category | status | initial_image | resolution_image | rejection_image | 
created_at | updated_at | resolved_at | closed_at
```

### Audit Log Table
```sql
id | complaint_id (FK) | user_id (FK) | user_role | from_state | 
to_state | remark | image_used | ip_address | created_at
```

### Additional Tables
- `feedback` - Store 1-5 star ratings
- `remarks` - Comments by any role
- `notifications` - In-app notifications
- Indexes on: `status`, `student_id`, `staff_id`, `complaint_id`

## 🎯 User Roles & Permissions

### Student
- ✅ Register & Login
- ✅ Raise complaints with images
- ✅ Track complaint status in real-time
- ✅ View remarks/timeline
- ✅ Confirm or reject resolution (with proof)
- ✅ Provide 1-5 star feedback on closure
- ❌ Cannot modify other students' complaints

### Staff
- ✅ View assigned complaints
- ✅ Update complaint status (Pending → In Progress → Resolved)
- ✅ Upload resolution proof images
- ✅ Add remarks/comments
- ✅ See performance metrics
- ❌ Cannot assign complaints to themselves

### Admin
- ✅ View all complaints and statistics
- ✅ Assign pending complaints to staff members
- ✅ Manage users (change roles, delete)
- ✅ View analytics & staff performance
- ✅ Handle system configuration
- ❌ Cannot submit complaints

## 🧪 Testing Scenarios

### Test Case 1: Complete Workflow
1. Login as **student1@college.edu**
2. Raise complaint with image (title: "Broken Chair in Lab B3")
3. Logout → Login as **admin@college.edu**
4. Assign to **staff1@college.edu**
5. Logout → Login as **staff1@college.edu**
6. Update status to Resolved with proof image
7. Logout → Login as **student1@college.edu**
8. Confirm resolution with 5-star rating
9. Check **Admin** reports → see analytics

### Test Case 2: Rejection Flow
1. Follow steps 1-6 above
2. At step 8, click "Reject" instead
3. Upload rejection proof image
4. Complaint returns to "In Progress"
5. Staff updates and submits again
6. Student confirms

### Test Case 3: Rate Limiting
1. Try to create 6 complaints in 1 hour
2. 6th attempt should fail with "Rate limit exceeded"

## 📈 Performance Optimizations

- **Database Indexes** on frequently queried columns
- **Context Manager** for proper connection handling
- **SQLite Transactions** for consistency
- **Lazy Image Thumbnails** generated on upload
- **Pagination** on complaint lists (future enhancement)

## 🚀 Production Deployment Tips

### Before Going Live:

1. **Change Secret Key**
   ```python
   # In app.py, change from:
   app.secret_key = os.environ.get('SECRET_KEY', 'dev-secret-key-...')
   # To use environment variable
   ```

2. **Disable Debug Mode**
   ```python
   app.run(debug=False)  # Set to False in production
   ```

3. **Use Production WSGI Server**
   ```bash
   pip install gunicorn
   gunicorn -w 4 -b 0.0.0.0:5000 app:app
   ```

4. **Add CSRF Protection** (using Flask-WTF)

5. **Setup HTTPS** with SSL certificates

6. **Database Backups** - Regular SQLite database exports

7. **Logging** - Implement file-based logging

8. **Error Monitoring** - Integrate Sentry or similar

## 🎓 VIVA Voce Preparation

### Common Questions & Answers

**Q: Why use SQLite instead of MySQL/PostgreSQL?**
A: SQLite is file-based, requires no server setup, perfect for BTech projects. Easy to transport and backup. For production with >1000 concurrent users, use PostgreSQL.

**Q: How does the state machine ensure accountability?**
A: Every transition is logged in `audit_log` with user, timestamp, and reason. RESOLVED→PENDING is forbidden to prevent staff evasion.

**Q: Why need 3 image validations?**
A: 
- Initial = Proof of issue
- Resolution = Proof work done
- Rejection = Proof issue remains
All ensure "trust but verify" accountability.

**Q: How to handle deleted staff with assigned complaints?**
A: In `delete_user()`, we set `staff_id = NULL`, keeping complaint history intact.

**Q: What about concurrent updates?**
A: SQLite has table-level locks. For production with high concurrency, add optimistic locking with version numbers.

### More Questions

1. Explain the complaint lifecycle with state transitions
2. What happens if admin deletes a staff member?
3. How are students prevented from reviewing other students' complaints?
4. Why is rate limiting important?
5. How does password security work in this system?

## 📞 Support

For issues or questions:
1. Check database.py for all CRUD operations
2. Review helpers.py for validation logic
3. Check app.py for route handling

## ✅ Checklist Before Submission

- [x] Code is well-commented
- [x] All 5 states working correctly
- [x] Image validation at 3 points
- [x] Audit trail implemented
- [x] Error handling on all routes
- [x] Role-based access control
- [x] README with setup instructions
- [x] Demo credentials provided

## 📄 License

This is a BTech 3rd year project. Use for educational purposes only.

---

**Built with ❤️ for Campus Complaint Management**
