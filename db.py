"""
Optimized Database Module for Face Recognition System
Handles MySQL database operations with connection pooling and error handling
"""

import pymysql
import os
from contextlib import contextmanager
from datetime import datetime

from dotenv import load_dotenv
load_dotenv()

# Configuration
DB_CONFIG = {
    "host": os.getenv("DB_HOST", "localhost"),
    "user": os.getenv("DB_USER", "root"),
    "password": os.getenv("DB_PASSWORD", ""),
    "database": os.getenv("DB_NAME", "faceapi_test"),
    "port": int(os.getenv("DB_PORT", 3306))
}


@contextmanager
def get_connection():
    """
    Context manager for database connections
    Ensures proper connection handling and automatic closing
    
    Usage:
        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT ...")
    """
    conn = None
    try:
        conn = pymysql.connect(
            host=DB_CONFIG['host'],
            user=DB_CONFIG['user'],
            password=DB_CONFIG['password'],
            database=DB_CONFIG['database'],
            port=DB_CONFIG['port'],
            charset='utf8mb4',
            cursorclass=pymysql.cursors.DictCursor
        )
        conn.autocommit(False)
        yield conn
    except pymysql.Error as e:
        print(f"❌ MySQL connection error: {e}")
        raise
    finally:
        if conn:
            conn.close()


def create_tables():
    """
    Create necessary database tables if they don't exist
    """
    try:
        with get_connection() as conn:
            cursor = conn.cursor()
            
            # Main users table
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS user_faces (
                id INT AUTO_INCREMENT PRIMARY KEY,
                face_code VARCHAR(255) UNIQUE NOT NULL,
                face_embedding LONGBLOB NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                last_login TIMESTAMP NULL,
                login_count INT DEFAULT 0
            )
            """)
            
            # Index for faster lookups
            cursor.execute("""
            SHOW INDEX FROM user_faces WHERE Key_name = 'idx_face_code'
            """)

            result = cursor.fetchone()

            if not result:
                cursor.execute("""
                CREATE INDEX idx_face_code ON user_faces(face_code)    
                """)
            
            # Login history table (optional, for audit trail)
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS login_history (
                id INT AUTO_INCREMENT PRIMARY KEY ,
                face_code VARCHAR(255) NOT NULL,
                login_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                success BOOLEAN,
                ip_address VARCHAR(45),
                FOREIGN KEY (face_code) REFERENCES user_faces(face_code)
            )
            """)
            
            conn.commit()
            print("✅ Database tables created/verified successfully")
            
    except Exception as e:
        print(f"❌ Failed to create tables: {e}")
        raise


def insert_users(face_code, face_embedding):
    """
    Insert a new user with face embedding
    
    Args:
        face_code: Unique identifier for the user (UUID hex)
        face_embedding: Binary face embedding data (bytes)
        
    Returns:
        True if successful, False otherwise
    """
    try:
        with get_connection() as conn:
            cursor = conn.cursor()
            
            cursor.execute("""
            INSERT INTO user_faces 
            (face_code, face_embedding, created_at, login_count)
            VALUES (%s, %s, %s, 0)
            """, (face_code, face_embedding, datetime.now()))
            
            conn.commit()
            print(f"✅ User registered: {face_code[:8]}...")
            return True
            
    except pymysql.IntegrityError:
        print(f"⚠️ User already exists: {face_code[:8]}...")
        return False
    except Exception as e:
        print(f"❌ Failed to insert user: {e}")
        return False


def get_all_face_embeddings():
    """
    Retrieve all face embeddings from database
    
    Returns:
        List of tuples: [(face_code, face_embedding), ...]
    
    FIX: Use dictionary access since DictCursor returns dicts, not tuples
    """
    try:
        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT face_code, face_embedding FROM user_faces")
            rows = cursor.fetchall()
            
            # FIX: Changed from row[0], row[1] to row['face_code'], row['face_embedding']
            # DictCursor returns dictionary objects, not tuples
            result = [(row['face_code'], row['face_embedding']) for row in rows]
            
            print(f"✅ Loaded {len(result)} faces from MySQL database")
            return result
            
    except Exception as e:
        print(f"❌ Failed to retrieve face embeddings: {e}")
        return []


def get_user_by_code(code):
    """
    Retrieve user information by face code
    
    Args:
        code: Face code (UUID hex string)
        
    Returns:
        Dictionary with user information, or None if not found
    
    FIX: Use dictionary access since DictCursor returns dicts, not tuples
    """
    try:
        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
            SELECT id, face_code, created_at, last_login, login_count
            FROM user_faces 
            WHERE face_code=%s
            """, (code,))
            
            row = cursor.fetchone()
            
            if row:
                # FIX: Changed from row[0], row[1], row[2], row[3], row[4]
                # to row['id'], row['face_code'], etc.
                # DictCursor returns dictionary objects, not tuples
                return {
                    'id': row['id'],
                    'face_code': row['face_code'],
                    'created_at': row['created_at'],
                    'last_login': row['last_login'],
                    'login_count': row['login_count']
                }
            return None
            
    except Exception as e:
        print(f"❌ Failed to retrieve user: {e}")
        return None


def update_login_time(face_code):
    """
    Update last login time and increment login count
    
    Args:
        face_code: Face code of the user
        
    Returns:
        True if successful, False otherwise
    """
    try:
        with get_connection() as conn:
            cursor = conn.cursor()
            
            cursor.execute("""
            UPDATE user_faces
            SET last_login = %s, login_count = login_count + 1
            WHERE face_code = %s
            """, (datetime.now(), face_code))
            
            conn.commit()
            
            if cursor.rowcount > 0:
                print(f"✅ Login time updated for: {face_code[:8]}...")
                return True
            else:
                print(f"⚠️ User not found: {face_code[:8]}...")
                return False
                
    except Exception as e:
        print(f"❌ Failed to update login time: {e}")
        return False


def log_login_attempt(face_code, success, ip_address=None):
    """
    Log a login attempt to history table
    
    Args:
        face_code: Face code attempting login
        success: Whether login was successful
        ip_address: Optional IP address of login attempt
        
    Returns:
        True if logged successfully, False otherwise
    """
    try:
        with get_connection() as conn:
            cursor = conn.cursor()
            
            cursor.execute("""
            INSERT INTO login_history
            (face_code, login_time, success, ip_address)
            VALUES (%s, %s, %s, %s)
            """, (face_code, datetime.now(), success, ip_address))
            
            conn.commit()
            return True
            
    except Exception as e:
        print(f"❌ Failed to log login attempt: {e}")
        return False


def delete_user(face_code):
    """
    Delete a user from the database
    
    Args:
        face_code: Face code of user to delete
        
    Returns:
        True if deleted, False otherwise
    """
    try:
        with get_connection() as conn:
            cursor = conn.cursor()
            
            cursor.execute("DELETE FROM user_faces WHERE face_code=%s", (face_code,))
            conn.commit()
            
            if cursor.rowcount > 0:
                print(f"✅ User deleted: {face_code[:8]}...")
                return True
            else:
                print(f"⚠️ User not found: {face_code[:8]}...")
                return False
                
    except Exception as e:
        print(f"❌ Failed to delete user: {e}")
        return False


def get_user_count():
    """
    Get total number of registered users
    
    Returns:
        Integer count of users
    
    FIX: Use dictionary access since DictCursor returns dicts, not tuples
    """
    try:
        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) as count FROM user_faces")
            row = cursor.fetchone()
            
            # FIX: Changed from row[0] to row['count']
            # DictCursor returns dictionary object with key 'count'
            return row['count'] if row else 0
            
    except Exception as e:
        print(f"❌ Failed to get user count: {e}")
        return 0


def get_recent_logins(limit=10):
    """
    Get recent login attempts
    
    Args:
        limit: Maximum number of records to return
        
    Returns:
        List of login history records
    
    FIX: Use dictionary access since DictCursor returns dicts, not tuples
    """
    try:
        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
            SELECT face_code, login_time, success, ip_address
            FROM login_history
            ORDER BY login_time DESC
            LIMIT %s
            """, (limit,))
            
            rows = cursor.fetchall()
            
            # FIX: Changed from row[0], row[1], row[2], row[3]
            # to row['face_code'], row['login_time'], etc.
            # DictCursor returns dictionary objects, not tuples
            return [{
                'face_code': row['face_code'],
                'login_time': row['login_time'],
                'success': row['success'],
                'ip_address': row['ip_address']
            } for row in rows]
            
    except Exception as e:
        print(f"❌ Failed to get recent logins: {e}")
        return []


def clear_all_users():
    """
    DANGER: Clear all users from database
    Use with caution!
    
    Returns:
        True if successful, False otherwise
    """
    try:
        confirm = input("⚠️ WARNING: This will delete ALL users! Type 'YES' to confirm: ")
        if confirm != "YES":
            print("❌ Cancelled")
            return False
        
        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM user_faces")
            cursor.execute("DELETE FROM login_history")
            conn.commit()
            
            print("✅ All users cleared from database")
            return True
            
    except Exception as e:
        print(f"❌ Failed to clear users: {e}")
        return False


def get_database_stats():
    """
    Get statistics about the database
    
    Returns:
        Dictionary with database statistics
    
    FIX: Use dictionary access since DictCursor returns dicts, not tuples
    """
    try:
        with get_connection() as conn:
            cursor = conn.cursor()
            
            # Get user count
            cursor.execute("SELECT COUNT(*) as count FROM user_faces")
            user_count_row = cursor.fetchone()
            # FIX: Changed from row[0] to row['count']
            user_count = user_count_row['count'] if user_count_row else 0
            
            # Get login history count
            cursor.execute("SELECT COUNT(*) as count FROM login_history")
            login_count_row = cursor.fetchone()
            # FIX: Changed from row[0] to row['count']
            login_count = login_count_row['count'] if login_count_row else 0
            
            return {
                'total_users': user_count,
                'total_logins': login_count,
                'database': DB_CONFIG['database'],
                'host': DB_CONFIG['host']
            }
            
    except Exception as e:
        print(f"❌ Failed to get database stats: {e}")
        return {}


# Test and utility functions
if __name__ == "__main__":
    print("=" * 50)
    print("Database Module Test")
    print("=" * 50)
    
    # Create tables
    create_tables()
    
    # Get stats
    stats = get_database_stats()
    print("\nDatabase Statistics:")
    for key, value in stats.items():
        print(f"  {key}: {value}")
    
    # Get all users
    users = get_all_face_embeddings()
    print(f"\nRegistered Users: {len(users)}")
    for i, (code, _) in enumerate(users[:5], 1):
        user = get_user_by_code(code)
        if user:
            print(f"  {i}. {code[:12]}... (created: {user['created_at']}, logins: {user['login_count']})")
    
    if len(users) > 5:
        print(f"  ... and {len(users) - 5} more")
    
    print("\n" + "=" * 50)