"""
CampusShield - PostgreSQL & Raw SQL Query Demonstrator
This script demonstrates the core production PostgreSQL / SQL queries used in CampusShield.
Run this script to show Sir:
1. Raw SQL queries with complex JOINs, Aggregations, and Constraints
2. Real-time execution of queries against the database
3. How SQLAlchemy ORM maps Python models directly to PostgreSQL SQL
"""

import os
import sys
from datetime import datetime
from sqlalchemy import text
from sqlalchemy.dialects import postgresql

from app import create_app, db
from app.models import User, AccessLog, PreRegistration, Gate, Department, Visitor

app = create_app()

QUERIES = [
    {
        "title": "1. Active Visitors Inside Campus (4-Table Relational JOIN)",
        "desc": "Retrieves all visitors currently inside campus with visitor profile, category, entry gate, and host details.",
        "sql": """SELECT 
    al.access_id_code AS log_code,
    al.person_type,
    v.full_name AS visitor_name,
    v.phone AS visitor_phone,
    g.name AS entry_gate,
    al.entry_time,
    al.status
FROM access_logs al
LEFT JOIN visitors v ON al.visitor_id = v.id
LEFT JOIN gates g ON al.gate_id = g.id
WHERE al.status = 'INSIDE'
ORDER BY al.entry_time DESC
LIMIT 5;"""
    },
    {
        "title": "2. Security Blacklist Verification (Compound SQL OR Query)",
        "desc": "Checks if an incoming visitor matches any active blacklist record by Phone, Govt ID, or Name.",
        "sql": """SELECT 
    id, name, phone, govt_id_number, reason, status
FROM blacklisted_visitors
WHERE status = 'ACTIVE'
  AND (phone = '9876543210' 
       OR govt_id_number = 'AADH-9999-8888' 
       OR LOWER(name) LIKE '%test%');"""
    },
    {
        "title": "3. Gate Traffic Analytics & Dwell Time (Aggregation & GROUP BY)",
        "desc": "Computes total entries, currently inside count, and average dwell duration grouped by physical security gate.",
        "sql": """SELECT 
    g.name AS gate_name,
    COUNT(al.id) AS total_entries,
    COALESCE(AVG(al.duration_minutes), 0) AS avg_duration_minutes,
    COUNT(CASE WHEN al.status = 'INSIDE' THEN 1 END) AS currently_inside
FROM gates g
LEFT JOIN access_logs al ON g.id = al.gate_id
GROUP BY g.id, g.name;"""
    },
    {
        "title": "4. Campus Member Digital Gate Lookup (Student Profile & Hostels JOIN)",
        "desc": "Resolves student profile without creating visitor logs (Zero-Log policy lookup).",
        "sql": """SELECT 
    s.college_id_number,
    s.first_name || ' ' || s.last_name AS full_name,
    d.name AS department,
    s.degree_program,
    h.name AS hostel,
    s.room_number,
    u.approval_status
FROM students s
JOIN users u ON s.user_id = u.id
JOIN departments d ON s.department_id = d.id
LEFT JOIN hostels h ON s.hostel_id = h.id
WHERE s.college_id_number = '25MCMC27'
LIMIT 1;"""
    },
    {
        "title": "5. Active Pre-Registrations by Host (Date Filter & Status)",
        "desc": "Fetches valid pre-registration passes created by a host user that are pending gate arrival.",
        "sql": """SELECT 
    pr.reference_code,
    pr.visitor_name,
    pr.visitor_phone,
    pr.visit_date,
    pr.purpose,
    pr.status,
    u.username AS host_id
FROM pre_registrations pr
JOIN users u ON pr.created_by_user_id = u.id
WHERE pr.status IN ('PENDING', 'APPROVED')
ORDER BY pr.visit_date ASC
LIMIT 5;"""
    },
    {
        "title": "6. User Directory & Role-Based Access Listing",
        "desc": "Lists users with their assigned system role and administrative approval status.",
        "sql": """SELECT 
    u.id,
    u.username AS college_id_or_user,
    u.email,
    r.name AS role_name,
    u.approval_status,
    u.is_active
FROM users u
JOIN roles r ON u.role_id = r.id
ORDER BY u.id ASC
LIMIT 10;"""
    }
]

def show_queries():
    print("=" * 80)
    print("      CAMPUSSHIELD - POSTGRESQL & RELATIONAL SQL QUERY DEMONSTRATION")
    print("=" * 80)
    print("Database Architecture: Relational PostgreSQL Schema (Dialect Compatible)")
    print("ORM Engine: SQLAlchemy (Compiles Python Models directly to SQL)")
    print("=" * 80 + "\n")

    with app.app_context():
        for i, item in enumerate(QUERIES, 1):
            print("-" * 80)
            print(f"[{item['title']}]")
            print(f"Purpose: {item['desc']}\n")
            print("PostgreSQL Query:")
            print(item['sql'])
            print("\nLive Query Execution Output:")
            try:
                res = db.session.execute(text(item['sql']))
                rows = res.fetchall()
                cols = res.keys()
                if rows:
                    col_str = " | ".join(str(c) for c in cols)
                    print(col_str)
                    print("-" * len(col_str))
                    for r in rows:
                        print(" | ".join(str(val) for val in r))
                else:
                    print("(Query executed successfully: 0 matching records returned)")
            except Exception as e:
                print(f"(Execution notice: {e})")
            print("-" * 80 + "\n")

        # Bonus: Show how SQLAlchemy ORM query compiles to PostgreSQL SQL
        print("=" * 80)
        print("BONUS: How SQLAlchemy ORM compiles Python to PostgreSQL SQL")
        print("=" * 80)
        orm_query = AccessLog.query.filter(AccessLog.status == 'INSIDE')
        pg_sql = str(orm_query.statement.compile(dialect=postgresql.dialect(), compile_kwargs={'literal_binds': True}))
        print("\nPython ORM Code:\n  AccessLog.query.filter(AccessLog.status == 'INSIDE')\n")
        print("Compiled PostgreSQL Statement:\n" + pg_sql)
        print("=" * 80)

if __name__ == '__main__':
    show_queries()
