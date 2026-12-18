import os
import sys
from datetime import datetime, timedelta

from app import create_app, db
from app.models import (
    Role, User, Department, Hostel, Gate, Student, Faculty, SecurityGuard,
    VisitorCategory, Visitor, PreRegistration, AccessLog, BlacklistedVisitor, SystemSetting
)

app = create_app()

def seed_database():
    with app.app_context():
        print("Dropping existing tables and creating fresh database schema...")
        db.drop_all()
        db.create_all()

        print("Seeding Roles...")
        r_admin = Role(name='ADMIN', description='Administrator with full system privileges')
        r_guard = Role(name='GUARD', description='Security Guard operating at campus gates')
        r_student = Role(name='STUDENT', description='Enrolled University Student')
        r_faculty = Role(name='FACULTY', description='University Faculty / Teaching Staff')
        db.session.add_all([r_admin, r_guard, r_student, r_faculty])
        db.session.commit()

        print("Seeding Departments...")
        d_scis = Department(code='SCIS', name='School of Computer and Information Sciences', building_location='SCIS Building, North Campus')
        d_phys = Department(code='PHYS', name='School of Physics', building_location='Science Complex, North Campus')
        d_chem = Department(code='CHEM', name='School of Chemistry', building_location='Science Complex, North Campus')
        d_hum = Department(code='HUM', name='School of Humanities', building_location='Humanities Building, South Campus')
        db.session.add_all([d_scis, d_phys, d_chem, d_hum])
        db.session.commit()

        print("Seeding Hostels...")
        h_mhk = Hostel(name='MHK Hostel', capacity=300, warden_contact='+91 40 2313 4001')
        h_mhj = Hostel(name='MHJ Hostel', capacity=300, warden_contact='+91 40 2313 4002')
        h_lh1 = Hostel(name='LH-1 Hostel', capacity=250, warden_contact='+91 40 2313 4003')
        db.session.add_all([h_mhk, h_mhj, h_lh1])
        db.session.commit()

        print("Seeding Gates...")
        g_south = Gate(gate_number='South Gate', name='South Gate', location_description='South Campus Entrance — Open 24x7')
        g_north = Gate(gate_number='North Gate', name='North Gate', location_description='North Campus Entrance — Open 24x7')
        db.session.add_all([g_south, g_north])
        db.session.commit()

        print("Seeding Visitor Categories...")
        cats = [
            VisitorCategory(name='Parent / Guardian', type_group='VISITOR', description='Parent or official guardian visit'),
            VisitorCategory(name='Guest', type_group='VISITOR', description='Personal guest or friend visit'),
            VisitorCategory(name='Official Visitor', type_group='VISITOR', description='Guest for official academic meeting'),
            VisitorCategory(name='Vendor / Supplier', type_group='VISITOR', description='Campus vendor or supplier representative'),
            VisitorCategory(name='Service Provider', type_group='WORKER', description='External service technician or contractor'),
            VisitorCategory(name='Delivery - Courier', type_group='DELIVERY', description='Courier or parcel delivery'),
            VisitorCategory(name='Delivery - Food', type_group='DELIVERY', description='Swiggy/Zomato food delivery'),
            VisitorCategory(name='Delivery - Online Shopping', type_group='DELIVERY', description='Amazon/Flipkart delivery driver'),
            VisitorCategory(name='Temp Worker - Electrician', type_group='WORKER', description='Electrical maintenance contractor'),
            VisitorCategory(name='Temp Worker - Plumber', type_group='WORKER', description='Plumbing repair contractor'),
            VisitorCategory(name='Temp Worker - Maintenance', type_group='WORKER', description='General repair / cleaning worker')
        ]
        db.session.add_all(cats)
        db.session.commit()

        print("Seeding Users and Profiles...")
        
        # 1. Admin User
        u_admin = User(username='admin', email='campusshield7@gmail.com', role_id=r_admin.id, approval_status='APPROVED', is_active=True)
        u_admin.set_password('Admin@123')
        db.session.add(u_admin)

        # 2. Security Guard User
        u_guard1 = User(username='guard1', email='guard1@uohyd.ac.in', role_id=r_guard.id, approval_status='APPROVED', is_active=True)
        u_guard1.set_password('Guard@123')
        db.session.add(u_guard1)
        db.session.flush()

        sg1 = SecurityGuard(
            user_id=u_guard1.id,
            badge_number='UOH-SG-001',
            first_name='Ramesh',
            last_name='Kumar',
            assigned_gate_id=g_north.id,
            phone='9849012345'
        )
        db.session.add(sg1)

        # 3. Active Student 1: Aarav Sharma (25MCMC27)
        u_student1 = User(username='25MCMC27', email='25mcmc27@uohyd.ac.in', role_id=r_student.id, approval_status='APPROVED', is_active=True)
        u_student1.set_password('Student@123')
        db.session.add(u_student1)
        db.session.flush()

        s_student1 = Student(
            user_id=u_student1.id,
            college_id_number='25MCMC27',
            first_name='Aarav',
            last_name='Sharma',
            department_id=d_scis.id,
            degree_program='Master of Computer Applications (MCA)',
            batch_year=2025,
            hostel_id=h_mhk.id,
            room_number='302',
            phone='9876543210',
            photo_url='https://images.unsplash.com/photo-1534528741775-53994a69daeb?w=400',
            id_card_proof_url='https://images.unsplash.com/photo-1618005182384-a83a8bd57fbe?w=400',
            is_inside_campus=True
        )
        db.session.add(s_student1)

        # 4. Active Student 2: Rohan Patel (25MCMC38)
        u_student2 = User(username='25MCMC38', email='25mcmc38@uohyd.ac.in', role_id=r_student.id, approval_status='APPROVED', is_active=True)
        u_student2.set_password('Student@123')
        db.session.add(u_student2)
        db.session.flush()

        s_student2 = Student(
            user_id=u_student2.id,
            college_id_number='25MCMC38',
            first_name='Rohan',
            last_name='Patel',
            department_id=d_scis.id,
            degree_program='Master of Computer Applications (MCA)',
            batch_year=2025,
            hostel_id=h_mhk.id,
            room_number='305',
            phone='9876543211',
            photo_url='https://images.unsplash.com/photo-1507003211169-0a1dd7228f2d?w=400',
            id_card_proof_url='https://images.unsplash.com/photo-1618005182384-a83a8bd57fbe?w=400',
            is_inside_campus=True
        )
        db.session.add(s_student2)

        # 5. Pending Student (For testing Admin Approval workflow)
        u_pending = User(username='25MCMC99', email='25mcmc99@uohyd.ac.in', role_id=r_student.id, is_active=False, approval_status='PENDING')
        u_pending.set_password('Student@123')
        db.session.add(u_pending)
        db.session.flush()

        s_pending = Student(
            user_id=u_pending.id,
            college_id_number='25MCMC99',
            first_name='Vikram',
            last_name='Singh',
            department_id=d_phys.id,
            degree_program='M.Sc Physics',
            batch_year=2025,
            phone='9876543999',
            photo_url='https://images.unsplash.com/photo-1500648767791-00dcc994a43e?w=400',
            id_card_proof_url='https://images.unsplash.com/photo-1618005182384-a83a8bd57fbe?w=400',
            is_inside_campus=False
        )
        db.session.add(s_pending)

        # 6. Active Faculty: Dr. K.V. Rao (UOH-FAC-101)
        u_faculty1 = User(username='UOH-FAC-101', email='kvrao@uohyd.ac.in', role_id=r_faculty.id, approval_status='APPROVED', is_active=True)
        u_faculty1.set_password('Faculty@123')
        db.session.add(u_faculty1)
        db.session.flush()

        f_faculty1 = Faculty(
            user_id=u_faculty1.id,
            employee_id='UOH-FAC-101',
            first_name='Dr. K.V.',
            last_name='Rao',
            department_id=d_scis.id,
            designation='Professor',
            office_location='Room 204, SCIS Building',
            phone='9848011223',
            photo_url='https://images.unsplash.com/photo-1500648767791-00dcc994a43e?w=400',
            id_card_proof_url='https://images.unsplash.com/photo-1618005182384-a83a8bd57fbe?w=400',
            is_inside_campus=True
        )
        db.session.add(f_faculty1)

        db.session.commit()

        print("Seeding Blacklist Records...")
        bl1 = BlacklistedVisitor(
            name='Suresh Verma',
            phone='9998887776',
            govt_id_number='1234-5678-9012',
            reason='Unauthorized entry attempt and security disturbance near Hostel block',
            added_by_user_id=u_admin.id
        )
        db.session.add(bl1)

        print("Seeding Pre-Registrations...")
        cat_parent = VisitorCategory.query.filter_by(name='Parent / Guardian').first()
        pr1 = PreRegistration(
            reference_code='PR-849201',
            created_by_user_id=u_student1.id,
            visitor_name='Sunil Sharma',
            visitor_phone='9123456789',
            govt_id_type='Aadhaar Card',
            govt_id_number='9876-5432-1098',
            vehicle_number='TS09AB1234',
            category_id=cat_parent.id,
            relationship='Brother',
            purpose='Personal Visit to UoH Campus',
            visit_date=datetime.utcnow().date(),
            status='PRE_REGISTERED'
        )
        db.session.add(pr1)

        print("Seeding System Settings...")
        setting = SystemSetting(
            key='retention_period_days',
            value='30',
            description='Retention period in days before completed EXITED records are archived'
        )
        db.session.add(setting)

        db.session.commit()
        print("Database seeding completed successfully!")

if __name__ == '__main__':
    seed_database()
