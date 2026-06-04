import sqlite3
from database import get_db
from helpers import hash_password

DATABASE = 'instance/complaints.db'

def init_db():
    """Create all database tables"""
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    # Users table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT CHECK(role IN ('student', 'staff', 'admin')) DEFAULT 'student',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    # Complaints table (core)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS complaints (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            staff_id INTEGER,
            title TEXT NOT NULL,
            description TEXT NOT NULL,
            category TEXT CHECK(category IN ('Academic', 'Hostel', 'Transport', 'Canteen', 'Other')),
            status TEXT CHECK(status IN ('pending', 'in_progress', 'resolved', 'closed')) DEFAULT 'pending',
            initial_image TEXT NOT NULL,
            resolution_image TEXT,
            rejection_image TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP,
            resolved_at TIMESTAMP,
            closed_at TIMESTAMP,
            FOREIGN KEY (student_id) REFERENCES users(id),
            FOREIGN KEY (staff_id) REFERENCES users(id)
        )
    """)
    
    # Feedback table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS feedback (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            complaint_id INTEGER NOT NULL,
            rating INTEGER CHECK(rating BETWEEN 1 AND 5),
            comment TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (complaint_id) REFERENCES complaints(id)
        )
    """)
    
    # Audit trail
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS audit_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            complaint_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            user_role TEXT NOT NULL,
            from_state TEXT,
            to_state TEXT NOT NULL,
            remark TEXT,
            image_used TEXT,
            ip_address TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (complaint_id) REFERENCES complaints(id),
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)
    
    # Remarks/comments
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS remarks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            complaint_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            remark TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (complaint_id) REFERENCES complaints(id),
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)
    
    # Notifications
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS notifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            complaint_id INTEGER,
            title TEXT NOT NULL,
            message TEXT NOT NULL,
            is_read INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)
    
    # Indexes for performance
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_complaints_status ON complaints(status)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_complaints_student ON complaints(student_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_complaints_staff ON complaints(staff_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_audit_complaint ON audit_log(complaint_id)")
    
    conn.commit()
    conn.close()
    print("✅ Database tables created successfully!")

def seed_sample_data():
    """Insert sample data for testing"""
    try:
        # Check if users already exist
        with get_db() as conn:
            count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
            if count > 0:
                print("⚠️  Sample data already exists. Skipping seed...")
                return
        
        # Insert sample users
        sample_users = [
            ('Admin User', 'admin@college.edu', hash_password('password123'), 'admin'),
            ('Staff One', 'staff1@college.edu', hash_password('password123'), 'staff'),
            ('Staff Two', 'staff2@college.edu', hash_password('password123'), 'staff'),
            ('Student One', 'student1@college.edu', hash_password('password123'), 'student'),
            ('Student Two', 'student2@college.edu', hash_password('password123'), 'student'),
        ]
        
        with get_db() as conn:
            for name, email, pwd_hash, role in sample_users:
                try:
                    conn.execute(
                        "INSERT INTO users (name, email, password, role) VALUES (?, ?, ?, ?)",
                        (name, email, pwd_hash, role)
                    )
                except sqlite3.IntegrityError:
                    pass  # User already exists
            conn.commit()
        
        print("✅ Sample data seeded successfully!")
        print("\n📋 Demo Credentials:")
        print("  Admin: admin@college.edu / password123")
        print("  Staff: staff1@college.edu / password123")
        print("  Student: student1@college.edu / password123")
        
    except Exception as e:
        print(f"❌ Error seeding data: {e}")

if __name__ == '__main__':
    import os
    os.makedirs('instance', exist_ok=True)
    
    init_db()
    seed_sample_data()
    print("\n✅ Database setup complete! Run 'python app.py' to start the server.")
